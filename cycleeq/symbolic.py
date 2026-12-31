"""A product of two transition systems in quantifier-free bit-vector logic.

The encoding deliberately uses a saturating 7-bit counter on one side and
a window-wide shift register on the other. A separate Python interpreter
validates concrete witnesses before the checker returns them.
"""

from __future__ import annotations

from typing import NamedTuple

import z3 as z

from .concrete import HALF, VARIANTS, check_window


class Frame(NamedTuple):
    seq: z.BitVecRef
    stamp: z.BitVecRef
    missing: z.BoolRef


class Counter(NamedTuple):
    n: z.BitVecRef
    seq: z.BitVecRef
    stamp: z.BitVecRef
    seen: z.BoolRef
    phase: z.BitVecRef


class Shift(NamedTuple):
    bits: z.BitVecRef
    seq: z.BitVecRef
    stamp: z.BitVecRef
    seen: z.BoolRef
    failed: z.BoolRef


class Visible(NamedTuple):
    phase: z.BitVecRef
    order: z.BoolRef
    missing: z.BoolRef


def word(i):
    return z.BitVecVal(i, 32)


def phase(n):
    return z.BitVecVal(n, 2)


def reset(window):
    check_window(window)
    no = z.BoolVal(False)
    return (
        Counter(z.BitVecVal(0, 7), word(0), word(0), no, phase(0)),
        Shift(z.BitVecVal(0, window), word(0), word(0), no, no),
    )


def symbolic_state(window):
    check_window(window)
    return (
        Counter(
            z.BitVec("n", 7),
            z.BitVec("prev", 32),
            z.BitVec("capture", 32),
            z.Bool("seen"),
            z.BitVec("phase", 2),
        ),
        Shift(
            z.BitVec("bits", window),
            z.BitVec("saved", 32),
            z.BitVec("time", 32),
            z.Bool("init"),
            z.Bool("failed"),
        ),
    )


def symbolic_frame(i):
    return Frame(
        z.BitVec(f"seq_{i}", 32), z.BitVec(f"stamp_{i}", 32), z.Bool(f"missing_{i}")
    )


def reference(s: Counter, f: Frame, window: int):
    delta = f.seq - s.seq
    order = z.And(s.seen, z.Or(delta == 0, z.UGE(delta, HALF), z.ULE(f.stamp, s.stamp)))
    reject = z.Or(f.missing, order)
    n = z.If(reject, 0, z.If(z.ULT(s.n, window), s.n + 1, s.n))
    mode = z.If(reject, phase(2), z.If(z.ULT(n, window), s.phase, phase(1)))
    state = Counter(
        n,
        z.If(reject, s.seq, f.seq),
        z.If(reject, s.stamp, f.stamp),
        z.Or(s.seen, z.Not(reject)),
        mode,
    )
    return state, Visible(mode, order, f.missing)


def candidate(s: Shift, f: Frame, window: int, variant: str):
    if variant not in VARIANTS:
        raise ValueError(variant)
    d = f.seq - s.seq
    valid = z.And(z.Extract(31, 31, d) == 0, d != 0)
    if variant == "unsigned":
        valid = z.UGT(f.seq, s.seq)
    elif variant == "duplicate":
        valid = z.Extract(31, 31, d) == 0
    elif variant == "half-range":
        valid = z.And(z.ULE(d, HALF), d != 0)
    fresh = (
        z.UGE(f.stamp, s.stamp) if variant == "equal-time" else z.UGT(f.stamp, s.stamp)
    )
    order = z.And(s.seen, z.Not(z.And(valid, fresh)))
    if variant == "mask-order":
        order = z.And(order, z.Not(f.missing))
    accept = z.Not(z.Or(f.missing, order))
    save = z.BoolVal(True) if variant == "rebase" else accept
    fill = (s.bits << 1) | 1
    clear = (
        s.bits
        if variant == "hold"
        else z.BitVecVal(int(variant == "warm-reset"), window)
    )
    bits = z.If(accept, fill, clear)
    ready = fill == (1 << window) - 1
    if variant == "early":
        ready = z.UGE(fill, (1 << (window - 1)) - 1)
    elif variant == "late":
        ready = s.bits == (1 << window) - 1
    failed = z.Or(s.failed, z.Not(accept))
    mode = z.If(z.And(accept, ready), phase(1), z.If(failed, phase(2), phase(0)))
    state = Shift(
        bits,
        z.If(save, f.seq, s.seq),
        z.If(save, f.stamp, s.stamp),
        z.Or(save, s.seen),
        failed,
    )
    return state, Visible(mode, order, f.missing)


def different(a: Visible, b: Visible):
    return z.Or(*(x != y for x, y in zip(a, b, strict=True)))


def relation(a: Counter, b: Shift, window: int):
    # n = window means all ones, including when the left shift overflows.
    width = max(7, window)
    run = (z.BitVecVal(1, width) << z.ZeroExt(width - 7, a.n)) - 1
    return z.And(
        z.ULE(a.n, window),
        b.bits == z.Extract(window - 1, 0, run),
        a.seen == b.seen,
        a.seq == b.seq,
        a.stamp == b.stamp,
        a.phase == z.If(a.n == window, phase(1), z.If(b.failed, phase(2), phase(0))),
    )
