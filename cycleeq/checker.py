"""Shortest finite counterexamples and separate relational induction obligations."""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path

import z3 as z

from .concrete import HALF, VARIANTS, WORD, Reference, Register, Sample, check_window
from .symbolic import (
    candidate,
    different,
    reference,
    relation,
    reset,
    symbolic_frame,
    symbolic_state,
)


def _solver(timeout_ms):
    if timeout_ms < 1:
        raise ValueError("timeout must be positive")
    solver = z.SolverFor("QF_BV")
    solver.set(timeout=timeout_ms)
    return solver


def _export(solver, folder, name):
    if folder:
        path = Path(folder)
        path.mkdir(exist_ok=True, parents=True)
        (path / f"{name}.smt2").write_text(
            "(set-logic QF_BV)\n" + solver.to_smt2(), encoding="utf8"
        )


def replay(frames, window, variant):
    ref, reg = Reference(), Register()
    rows = []
    for tick, frame in enumerate(frames):
        ref, a = ref.step(frame, window)
        reg, b = reg.step(frame, window, variant)
        rows.append(
            {
                "tick": tick,
                "input": asdict(frame),
                "streak": ref.streak,
                "register": format(reg.bits, f"0{window}b"),
                "left": [a.health.name, a.rejects],
                "right": [b.health.name, b.rejects],
                "different": a != b,
            }
        )
    return rows


def _readable_model(solver, frames):
    """Prefer ordinary frames and small boundary examples without losing a witness.

    All constraints here are optional and added only AFTER a SAT result.
    This changes the presentation, never the length or existence decision.
    """
    model = solver.model()

    def prefer(*constraints):
        nonlocal model
        solver.push()
        solver.add(*constraints)
        result = solver.check()
        if result == z.sat:
            model = solver.model()
        solver.pop()
        if result == z.sat:
            solver.add(*constraints)
            return True
        return False

    for t, f in enumerate(frames, 4):
        prefer(z.Not(f.missing))
        prefer(f.stamp == t)
    for i, f in enumerate(frames):
        for v in dict.fromkeys([i, 0, 1, WORD - 1, HALF, HALF - 1]):
            if prefer(f.seq == v):
                break
    return model


def bounded(
    variant="register",
    window=5,
    bound=12,
    *,
    scenario="any",
    timeout_ms=5000,
    export=None,
):
    """A clock advances by 10 ms. Age is 0, 1, 2 or 3 ticks at each call."""
    check_window(window)
    if (
        not 1 <= bound <= 1000
        or scenario not in {"any", "recovery"}
        or variant not in VARIANTS
    ):
        raise ValueError("invalid bound, scenario or implementation")
    a, b = reset(window)
    solver = _solver(timeout_ms)
    frames = []
    meta = {"variant": variant, "window": window, "scenario": scenario}
    for i in range(bound):
        f = symbolic_frame(i)
        frames.append(f)
        now = i + 4
        solver.add(z.UGE(f.stamp, now - 3), z.ULE(f.stamp, now))
        if scenario == "recovery":
            solver.add(f.seq == i, f.stamp == now, f.missing == (i == window))
        a, x = reference(a, f, window)
        b, y = candidate(b, f, window, variant)
        mismatch = different(x, y)
        solver.push()
        solver.add(mismatch)
        _export(solver, export, f"depth-{i + 1:03d}")
        decision = solver.check()
        if decision == z.unknown:
            return {
                **meta,
                "status": "unknown",
                "checked": i,
                "reason": solver.reason_unknown(),
            }
        if decision == z.sat:
            model = _readable_model(solver, frames)
            samples = [
                Sample(
                    model.eval(q.seq, model_completion=True).as_long(),
                    model.eval(q.stamp, model_completion=True).as_long(),
                    z.is_true(model.eval(q.missing, model_completion=True)),
                )
                for q in frames
            ]
            rows = replay(samples, window, variant)
            if [row["tick"] for row in rows if row["different"]] != [i]:
                raise AssertionError("symbolic witness failed independent replay")
            return {**meta, "status": "different", "length": i + 1, "trace": rows}
        solver.pop()
        solver.add(z.Not(mismatch))
        # The prefix just proved the two order flags equal. Replace only
        # this already-proved subexpression in the next register state.
        # Future flags and all other state fields remain unconstrained.
        # Without this merge, even equivalent saved histories fork twice
        # at every tick, hiding the shared input from bit blasting.
        b = type(b)(*(z.substitute(expr, (y.order, x.order)) for expr in b))
    return {**meta, "status": "bounded", "checked": bound}


def induct(variant="register", window=5, *, timeout_ms=5000, export=None):
    """Prove initialization, matching outputs and preservation over arbitrary inputs.

    Failure at an arbitrary related state is not a reachable counterexample.
    The two proof modes intentionally have distinct return types and labels.
    """
    check_window(window)
    a, b = symbolic_state(window)
    f = symbolic_frame("arbitrary")
    a1, x = reference(a, f, window)
    b1, y = candidate(b, f, window, variant)
    related = relation(a, b, window)
    goals = {
        "nonempty": (related, z.sat),
        "initial": (z.Not(relation(*reset(window), window)), z.unsat),
        "outputs": (z.And(related, different(x, y)), z.unsat),
        "preserved": (z.And(related, z.Not(relation(a1, b1, window))), z.unsat),
    }
    status = "proved"
    checks = {}
    for name, (query, goal) in goals.items():
        solver = _solver(timeout_ms)
        solver.add(query)
        _export(solver, export, name)
        decision = solver.check()
        checks[name] = str(decision)
        if decision == z.unknown:
            status = "unknown"
            checks[name + "_reason"] = solver.reason_unknown()
        elif decision != goal and status != "unknown":
            status = "not_inductive"
    return {
        "status": status,
        "variant": variant,
        "window": window,
        "obligations": checks,
    }
