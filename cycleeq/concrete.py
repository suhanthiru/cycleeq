"""Solver-free reference and an independently implemented shift-register gate.

The input boundary is after the other sensor checks, before the ordering check.
Timestamps are capture ticks, and the sequence field is a uint32. Tick zero
is an ordinary timestamp. The boolean 'seen' is the initialization sentinel.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum

WORD = 2**32
HALF = WORD // 2
ORDER = 4
VARIANTS = (
    "register",
    "early",
    "late",
    "warm-reset",
    "hold",
    "rebase",
    "unsigned",
    "duplicate",
    "half-range",
    "equal-time",
    "mask-order",
)


class Health(IntEnum):
    WAITING = 0
    ACTIVE = 1
    DEGRADED = 2


@dataclass(frozen=True, slots=True)
class Sample:
    seq: int
    stamp: int
    missing: bool = False

    def __post_init__(self) -> None:
        if any(type(n) is not int or not 0 <= n < WORD for n in (self.seq, self.stamp)):
            raise ValueError("seq and stamp must be uint32 values")
        if type(self.missing) is not bool:
            raise ValueError("missing must be a boolean")


@dataclass(frozen=True, slots=True)
class Output:
    health: Health
    rejects: int

    @property
    def enabled(self) -> bool:
        return self.health == Health.ACTIVE


def check_window(window: int) -> None:
    if type(window) is not int or not 1 <= window <= 100:
        raise ValueError("the controller accepts windows in [1, 100]")


@dataclass(frozen=True, slots=True)
class Reference:
    streak: int = 0
    last: Sample | None = None
    health: Health = Health.WAITING

    def advance(
        self, rejects: int, window: int, frame: Sample | None = None
    ) -> Reference:
        """Replay an already computed bit mask, as in the upstream trace."""
        check_window(window)
        if rejects:
            return Reference(0, self.last, Health.DEGRADED)
        streak = min(self.streak + 1, window)
        return Reference(
            streak, frame, Health.ACTIVE if streak == window else self.health
        )

    def step(self, frame: Sample, window: int) -> tuple[Reference, Output]:
        rejects = int(frame.missing)
        if self.last is not None:
            distance = (frame.seq - self.last.seq) % WORD
            if not 0 < distance < HALF or frame.stamp <= self.last.stamp:
                rejects |= ORDER
        state = self.advance(rejects, window, frame)
        return state, Output(state.health, rejects)


@dataclass(frozen=True, slots=True)
class Register:
    bits: int = 0
    saved: Sample | None = None
    failed: bool = False

    def step(
        self, frame: Sample, window: int, variant: str = "register"
    ) -> tuple[Register, Output]:
        check_window(window)
        if variant not in VARIANTS:
            raise ValueError(variant)
        backwards = False
        if self.saved is not None:
            offset = (frame.seq - self.saved.seq) & (WORD - 1)
            wrong_seq = offset == 0 or bool(offset & HALF)
            if variant == "unsigned":
                wrong_seq = frame.seq <= self.saved.seq
            elif variant == "duplicate":
                wrong_seq = bool(offset & HALF)
            elif variant == "half-range":
                wrong_seq = offset == 0 or offset > HALF
            backwards = (
                wrong_seq
                or frame.stamp < self.saved.stamp
                or (variant != "equal-time" and frame.stamp == self.saved.stamp)
            )
            if variant == "mask-order" and frame.missing:
                backwards = False
        flags = int(frame.missing) | (ORDER if backwards else 0)
        if flags:
            retained = self.bits if variant == "hold" else int(variant == "warm-reset")
            saved = frame if variant == "rebase" else self.saved
            return Register(retained, saved, True), Output(Health.DEGRADED, flags)
        mask = (1 << window) - 1
        bits = ((self.bits << 1) | 1) & mask
        phase = Health.DEGRADED if self.failed else Health.WAITING
        ready = bits == mask
        if variant == "early":
            ready = bits >= mask >> 1
        if variant == "late":
            ready = self.bits == mask
        return Register(bits, frame, self.failed), Output(
            Health.ACTIVE if ready else phase, 0
        )
