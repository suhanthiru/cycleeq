# Verification record

| Artifact | How to read it |
|---|---|
| [Induction](induction.json) | One product-machine proof per supported recovery window, 1 through 100 |
| [Shortest traces](divergences.json) | Per-tick inputs, health, rejection bits, streak and register for ten intentional faults |
| [C replay counts](native.json) | Number of traces and samples checked against both compiled implementations |
| [Second solver](crosscheck.json) | 400 cvc5 induction decisions plus 42 fresh prefix queries, with C replay of all eleven cvc5 counterexamples |
| [CBMC record](cbmc.json) | Stationary C harness, baseline and early-enable control |

```sh
cmake -S native -B build/native -DCMAKE_BUILD_TYPE=Release
cmake --build build/native --config Release
python -m cycleeq.bench --native build/native/gate_replay
python -m cycleeq.crosscheck --native build/native/gate_replay
```

Install the test dependencies for cvc5. On Visual Studio use
`build/native/Release/gate_replay.exe` in both Python commands.
Results go under `build/results`. Witnesses can differ by solver
version. The recorded witnesses are independently replayed in the test suite.

The second solver is pinned to cvc5 1.5.0. An earlier 1.3.2 Windows run
intermittently failed while parsing correctly typed bit-vector declarations.
The Windows and Linux jobs now both check the full set of obligations and
replay the resulting models. A smaller regression test reuses the symbol
`bits` at 106 successive widths and checks the exact unsigned model value.

The C harness links the pinned, unmodified reference controller and a
two-word shift-register gate. Each challenge includes an ordinary sequence
wrap, dropout and restoration, plus seeded boundary values and stale orders.
The controller is run in pass-through mode with positive demand. A nonzero
wheel command while inhibited, or zero while enabled on this fixture, fails
the harness. Zero and positive **command** refer to software outputs, with
no physical actuator model. The Python reference and candidate must match
their own C outputs at every call. A mismatch between implementations is
expected in the ten faulty traces.

The 128-bit C register leaves old bits above the selected window. Since
only the bit at index window−1 is observed and shifts are toward higher
indices, older high bits cannot flow back into the window. C testing is
separate evidence from the proof about the symbolic machines.
