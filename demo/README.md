# Offline C trace explorer

Open [docs/index.html](../docs/index.html) in a current browser. The file
contains a WebAssembly reactor with no imports. It runs the pinned
[controller](../reference/chassis.c), [gate](../native/gate.c) and a
[small interface](../native/browser.c). The [JavaScript bridge](runtime.js)
unpacks outputs and masks the register to the selected width. All decisions
come from C. The original recording uses a separate view because its raw
packet sequence was never logged.

## Exercises

1. Choose the recovery demo. At tick 5, compare both storage values after
   one missing sample. At tick 9 both accept the input but disagree about
   activation. Add one tick and observe the reference catching up.
2. Select the half-range case. Change the second sequence from 2147483648
   to 2147483647. Rerun and compare the rejection masks.
3. With the hidden-reason case, inspect the flags even though health agrees.
4. Try the clean rewrite or change the recovery window. Edits restart
   execution from reset. Custom traces carry no shortest-prefix claim.

## Build and audit

Use Python 3.12, Node 22 and a Chromium installation. Set CHROMIUM to
the path to Chrome or run `python -m playwright install chromium`.

```sh
python -m pip install -e ".[web]"
python -m cycleeq.web --compile --check
python demo/smoke.py
```

The first check compiles the C sources with the pinned Zig C toolchain
and replays both the new and embedded modules against Python. It checks
all 100 clean windows and every mutation at windows 1, 5, 63, 64, 65
and 100. With eleven example cases this gives 171 traces and 49,382
ticks. The build check compares the rest of the page against its sources.
Browser tests exercise input editing, trace selection, navigation,
the recorded simulation, the proof controls and offline loading.

To regenerate after changing source files, run
`python -m cycleeq.web --compile` and `python demo/smoke.py --preview`.
The C sources use a shared [positive-demand fixture](../native/fixture.h).
They exercise more realistic frame ages than the narrower CBMC fixture.
The solver runs during witness generation and induction. In the browser
the program only replays and simulates.
