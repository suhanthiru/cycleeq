"""Differential testing and witness replay at the compiled C boundary."""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path
from random import Random

from .checker import bounded
from .concrete import HALF, VARIANTS, WORD, Reference, Register, Sample


def challenge(window: int, rng: Random):
    # Exercise both uint64 limbs. Force a wrap, a dropout, and a complete recovery.
    start = WORD - 3
    for t in range(2 * window + 8):
        yield Sample((start + t) % WORD, t + 4, t == window + 2)
    seq = (start + 2 * window + 7) % WORD
    for t in range(2 * window + 8, 2 * window + 208):
        seq = (
            seq
            + rng.choice([1, 1, 1, 1, 1, 0, -1, HALF, HALF - 1, rng.randrange(WORD)])
        ) % WORD
        yield Sample(seq, t + 4 - rng.choice([0, 0, 1, 2, 3]), rng.randrange(10) == 0)


def compare(executable, cases):
    lines = []
    expected = []
    for tag, window, variant, frames in cases:
        lines.append(f"{window} {VARIANTS.index(variant)} {len(frames)}")
        left, right = Reference(), Register()
        for t, sample in enumerate(frames):
            lines.append(f"{sample.seq} {sample.stamp} {int(sample.missing)}")
            left, a = left.step(sample, window)
            right, b = right.step(sample, window, variant)
            expected.append((tag, t, (a.health, a.rejects, b.health, b.rejects)))
    run = subprocess.run(
        [str(Path(executable).resolve())],
        input="\n".join(lines) + "\n",
        text=True,
        stdout=subprocess.PIPE,
        check=True,
        timeout=90,
    )
    output = run.stdout.splitlines()
    for (tag, t, want), row in zip(expected, output, strict=True):
        actual = tuple(map(int, row.split()))
        if actual != want:
            raise AssertionError(f"{tag}, tick {t}: C {actual} != Python {want}")
    return {"traces": len(cases), "samples": len(expected)}


def evidence(executable):
    cases = []
    for v in VARIANTS[1:]:
        result = bounded(v)
        if result["status"] != "different":
            raise AssertionError(result)
        frames = [Sample(**r["input"]) for r in result["trace"]]
        cases.append((v, 5, v, frames))
    replay = compare(executable, cases)
    trials = []
    for window in range(1, 101):
        for seed in range(4):
            frames = list(challenge(window, Random(1709 * window + seed)))
            trials.append((f"{window}/{seed}", window, "register", frames))
    return {"divergences": replay, "register": compare(executable, trials)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    print(json.dumps(evidence(parser.parse_args().executable), indent=2))
