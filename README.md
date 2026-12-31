# CycleEq

When a controller drops a sensor sample, can a rewrite let torque resume one
10 ms tick early?

The reference is the recovery gate in a [100 Hz C11 chassis
testbench](reference/README.md). A counter counts consecutive acceptable frames.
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
