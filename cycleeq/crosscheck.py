"""Ask cvc5 to recheck induction and independently find shortest fault witnesses.

The BMC expression here is unrolled without prefix substitution or incremental
solving. Every depth is a fresh SMT-LIB query with explicit prefix agreement.
Both backends share the symbolic step definitions. Python and C provide
independently written transition implementations.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import cvc5
import z3

from .checker import induct, replay
from .concrete import Sample
from .symbolic import candidate, different, reference, reset, symbolic_frame


def solve(source, timeout_ms=15000):
    # Each query has its own term manager, parser and solver. In particular
    # the symbol 'bits' changes sort as the recovery window changes.
    manager = cvc5.TermManager()
    s = cvc5.Solver(manager)
    s.setOption("tlimit-per", str(timeout_ms))
    s.setOption("produce-models", "true")
    p = cvc5.InputParser(s)
    p.setStringInput(cvc5.InputLanguage.SMT_LIB_2_6, source, "cycleeq")
    sym = p.getSymbolManager()
    answer = None
    while True:
        command = p.nextCommand()
        if command.isNull():
            break
        output = command.invoke(s, sym).strip()
        if command.getCommandName() == "check-sat":
            if output not in ("sat", "unsat") or answer is not None:
                raise RuntimeError("inconclusive or duplicate query: " + output)
            answer = output
        elif output:
            raise RuntimeError(output)
    if answer is None:
        raise ValueError("missing satisfiability query")
    model = {}
    if answer == "sat":
        for x in sym.getDeclaredTerms():
            value = s.getValue(x)
            model[x.getSymbol()] = (
                value.getBooleanValue()
                if value.isBooleanValue()
                else int(value.getBitVectorValue(10))
            )
    return answer, model


def unmerged(variant, limit, window=5, scenario="any"):
    a, b = reset(window)
    constraints = []
    answers = []
    for i in range(limit):
        frame = symbolic_frame(i)
        constraints.extend([z3.UGE(frame.stamp, i + 1), z3.ULE(frame.stamp, i + 4)])
        if scenario == "recovery":
            constraints.extend(
                [frame.seq == i, frame.stamp == i + 4, frame.missing == (i == window)]
            )
        a, x = reference(a, frame, window)
        b, y = candidate(b, frame, window, variant)
        mismatch = different(x, y)
        # Only serialize via Z3. cvc5 alone solves these unmerged queries.
        formula = z3.SolverFor("QF_BV")
        formula.add(*constraints, mismatch)
        verdict, assignment = solve("(set-logic QF_BV)\n" + formula.to_smt2())
        answers.append(verdict)
        if verdict == "sat":
            frames = [
                Sample(
                    assignment[f"seq_{j}"],
                    assignment[f"stamp_{j}"],
                    assignment[f"missing_{j}"],
                )
                for j in range(i + 1)
            ]
            if not all(1 + j <= f.stamp <= 4 + j for j, f in enumerate(frames)):
                raise ValueError("model outside the age envelope")
            trace = replay(frames, window, variant)
            if [row["tick"] for row in trace if row["different"]] != [i]:
                raise ValueError("cvc5 counterexample failed independent replay")
            return answers, frames
        constraints.append(z3.Not(mismatch))
    return answers, []


def audit(native=None):
    totals = Counter()
    witnesses = []
    with TemporaryDirectory() as folder:
        for n in range(1, 101):
            result = induct(window=n, export=folder)
            if result["status"] != "proved":
                raise ValueError("inconclusive Z3 result")
            for goal, want in result["obligations"].items():
                got, _ = solve(
                    (Path(folder) / (goal + ".smt2")).read_text(encoding="utf8")
                )
                if got != want:
                    raise ValueError((n, goal, want, got))
                totals[got] += 1
            if n % 25 == 0:
                print(f"cvc5 rechecked {n} windows", flush=True)
    faults = json.loads(Path("results/divergences.json").read_text(encoding="utf8"))
    faults.append({"variant": "warm-reset", "length": 10, "scenario": "recovery"})
    cases = []
    for r in faults:
        key = r["variant"]
        seq, frames = unmerged(key, r["length"], scenario=r["scenario"])
        if len(frames) != r["length"]:
            raise ValueError("minimal length differs from Z3 for " + key)
        cases.append((key, 5, key, frames))
        witnesses.append(
            {
                "variant": key,
                "scenario": r["scenario"],
                "depths": seq,
                "minimum": len(frames),
            }
        )
    out = {
        "solver": f"cvc5 {cvc5.__version__}",
        "induction": dict(totals),
        "fresh_bmc_queries": sum(len(v["depths"]) for v in witnesses),
        "distinctions": witnesses,
    }
    if native:
        from .native import compare

        out["native_replay"] = compare(native, cases)
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--native", type=Path, help="also replay cvc5 models in both compiled gates"
    )
    p.add_argument("--out", type=Path, default=Path("build/results/crosscheck.json"))
    args = p.parse_args()
    result = audit(args.native)
    args.out.parent.mkdir(exist_ok=True, parents=True)
    args.out.write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf8", newline="\n"
    )
    print(
        result["induction"],
        result["fresh_bmc_queries"],
        result.get("native_replay", ""),
    )


if __name__ == "__main__":
    main()
