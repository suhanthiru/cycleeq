# The C boundary

The two checks here answer different questions.

## 1. Does the control projection of the C rewrite preserve the relation?

`python native/verify.py` with [CBMC 6.11.0](https://github.com/diffblue/cbmc/releases/tag/cbmc-6.11.0)
and a C preprocessor on PATH. The [CI job](../.github/workflows/check.yml)
uses the pinned Ubuntu package. The [local result](../results/cbmc.json)
records the commands and individual assertions. The test requires an equality
failure when the early-enable fault is substituted.

On Windows, run the check from **Developer PowerShell for Visual Studio**
so that the Microsoft C preprocessor and its include paths are available.
Both `Get-Command cl` and `Get-Command cbmc` should resolve there.

The harness links [the original C](../reference/chassis.c) and the candidate
in [gate.c](gate.c). It checks reset and **one arbitrary related step**.
The window is any integer in 1–100. The counter is any streak up to that
window. Only the window's low bits matter. Unobserved older bits, sequence,
capture, history-valid and failure fields are symbolic. Initialization and
the next-state relation, including saved frame and phase, are asserted
separately from the comparison of health and rejection flags.

The bound of six unwinds the fixed wheel loops with unwinding assertions
enabled. It does not cap the number of control cycles in the induction
argument. A single parameterized check covers all legal windows. The raw
property count includes compiler and library obligations and is not a count
of independent controller properties.

**Boundary.** This proof uses the base calibration, pass-through strategy,
zero demand, stationary state and steering, and one symbolic missing-wheel
bit. Exactly representable 32-bit tick labels are supplied as doubles with
now equal to capture. The age check therefore passes. Labels need not be
ordered across calls. This exercises the timestamp order predicate, without
proving a floating-point conversion or the 35 ms age threshold. The sole
trigonometric replacement is tan(0) = 0, with an assertion requiring its
argument to equal zero. For portable CBMC semantics, the proof-only
[translation unit](chassis_proof.c) expands isfinite on double arguments
as the two ordered bounds from −DBL_MAX through DBL_MAX. This avoids an
unmodeled glibc compiler builtin. The native tests use the system math library.
The remaining control state is initialized to zero
and its closure under this fixture is checked.

## 2. Do the actual programs match their executable models on positive demand?

The executable in [replay.c](replay.c) runs the real library math, a 10 ms
clock, capture ages 0–30 ms, positive driver demand and the unmodified
controller. [The runner](../cycleeq/native.py) compares both programs with
their Python implementations at every step. See the [reproduction steps](../results/README.md).
This broadens coverage of the fixture without changing the formal theorem.
