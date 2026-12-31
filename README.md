# CycleEq

[![Verification](https://github.com/suhanthiru/cycleeq/actions/workflows/check.yml/badge.svg)](https://github.com/suhanthiru/cycleeq/actions/workflows/check.yml)

**Can a rewrite reopen a controller’s gate one tick early?** At 100 Hz,
one stale register bit is enough. CycleEq checks a C counter against a
shift register, proves when they agree and finds the shortest input that
exposes each of ten intentionally faulty rewrites.

[Download the offline explorer](https://github.com/suhanthiru/cycleeq/raw/refs/heads/main/docs/index.html)
 · [C proof scope](native/README.md)
 · [Ten counterexamples](results/divergences.json)
 · [Reproduce the checks](results/README.md)

[![After the loss at tick 5, four good frames cause the faulty register to enable at tick 9 while the counter stays degraded.](docs/recovery.png)](demo/README.md)

Open [docs/index.html](docs/index.html) locally. Click **Add tick** to
see the reference recover at tick 10. Choose **Try clean rewrite** to
remove the fault. Edit a sensor input or select **Repeated sequence** to
see how an ordering error changes the rejection mask. The explorer runs
both C implementations as embedded WebAssembly, entirely offline.

## What passed

| Question | Evidence |
|---|---|
| Does the clean register agree for arbitrary trace lengths? | [Z3 relational induction for 100/100 window sizes](results/induction.json), [all 400 queries rechecked by cvc5](results/crosscheck.json) |
| Does the C code preserve the relation? | [CBMC checks reset and one arbitrary step](results/cbmc.json) on a fixed stationary fixture. The early-enable control fails as required. |
| Can the model distinguish faulty rewrites? | [10/10 mutations](results/divergences.json) have shortest witnesses of 2–6 ticks under the default input envelope. All replay in C. |
| Do the native programs match their Python models? | [123,600 additional samples](results/native.json) across 400 positive-demand traces |
| Does the recorded controller follow the recovery rule? | [600 software-in-the-loop samples](reference/demo-drop_and_late.csv) with both loss and lateness |

The picture shows a separate **recovery-only** scenario. Requiring a
successful startup before the loss increases the shortest warm-reset
witness from five ticks to ten.

## Why this controller

The reference is the recovery gate in my [100 Hz C11 chassis
testbench](reference/README.md). The counter records consecutive acceptable frames.
A second implementation shifts accepted frames into a bit register. The observable
outputs are the health state and rejection mask. Closed gates must request zero
torque. Vehicle dynamics, payload decoding and the enabled torque law are outside
this comparison.

## Replay a real simulation trace

```sh
python -m pip install -e ".[test]"
python -m cycleeq.replay reference/demo-drop_and_late.csv
python -m pytest -q
```

The 600-sample recording first enables at 0.04 s, drops to degraded at 1.70 s
and re-enables at 1.96 s. The first complete sample after the drop is at 1.92 s.
Counting that sample as the first of five gives a 40 ms interval. A four-frame
threshold fails the replay during startup, before the injected drop.

The CSV records the decision inputs after validation. The [executable
model](cycleeq/concrete.py) also supports raw ordering decisions on 32-bit
sequence numbers and nonwrapping capture ticks. The synthetic missing bit
represents a failed upstream sensor check. The model retains the last accepted
frame across a rejection.

## Ask two different questions

```sh
python -m cycleeq prove register --window 5 --export build/proof
python -m cycleeq bmc register --bound 12
python -m cycleeq bmc warm-reset --scenario recovery
```

The last command intentionally returns exit code 1. After five good frames and a loss
at tick 5, the faulty register retains a one. At tick 9, four good frames have
arrived. The register reads `11111` and erroneously enables one tick early.

| Result | Meaning | Exit |
|---|---|---|
| proved | Initialization, observation agreement and preservation hold for this window | 0 |
| bounded | All checked prefixes agree in the specified scenario | 0 |
| different | A shortest divergent prefix replayed in Python | 1 |
| unknown | A solver check was inconclusive | 2 |
| not_inductive | The supplied relation failed. Reachability remains open | 3 |

In the default bounded scenario the environment supplies any 32-bit sequence,
any missing bit, and a sample captured zero to three ticks ago. At each length
the [checker](cycleeq/checker.py) asks whether the observations can differ.
After an UNSAT answer it substitutes the now-proved ordering flag equality into
the next state. Only after a SAT answer does it try to simplify the witness.
The restricted recovery scenario fixes five consecutive good samples (for the
default window), one missing sample, then fresh ordered samples.

The [induction step](cycleeq/symbolic.py) ranges over all input triples, including
captures outside the replay timing envelope. The relation requires matching
saved frames, a streak n in range, the low n register bits set and all others
clear, and the corresponding phase. A sticky failure bit distinguishes initial
waiting from recovery. A satisfiable relation alone is insufficient. Separate
queries check the reset pair, observations, and successor relation. Exported
SMT-LIB queries include the satisfiable nonemptiness check.

The [second solver](cycleeq/crosscheck.py) also constructs a fresh,
unmerged formula for each prefix. It checks all earlier outputs for
agreement in that query. This avoids relying on the primary checker's
substitution step. Both solvers agree on all minimum lengths. The two
paths share the symbolic step definitions, so this check alone would
miss an error in those definitions. Replaying cvc5's own assignments
through Python and C supplies another check.

## Audit trail

- [Two concrete machines](cycleeq/concrete.py) and their [symbolic encodings](cycleeq/symbolic.py)
- [Pinned controller](reference/chassis.c), [C rewrite](native/gate.c) and [C harness](native/induction.c)
- [WebAssembly build and tests](demo/README.md) and [verification workflow](.github/workflows/check.yml)

CycleEq is an AI-assisted verification project. OpenAI Codex helped implement
the checker, proofs, experiments, interface and documentation. The original
testbench is pinned separately. This study makes no physical safety claim.
