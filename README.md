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
