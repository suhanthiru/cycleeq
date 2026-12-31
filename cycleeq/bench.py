"""Generate reviewable proof outcomes and the replayable mutation suite."""

import argparse
import json
from pathlib import Path

from .checker import bounded, induct
from .concrete import VARIANTS
from .native import evidence


def run(out):
    out.mkdir(parents=True, exist_ok=True)
    proofs = [induct(window=i) for i in range(1, 101)]
    if not all(p["status"] == "proved" for p in proofs):
        raise AssertionError([p for p in proofs if p["status"] != "proved"])
    (out / "induction.json").write_text(
        json.dumps(proofs, indent=2) + "\n", encoding="utf8"
    )
    results = []
    for variant in VARIANTS[1:]:
        hit = bounded(variant)
        if hit["status"] != "different":
            raise AssertionError(hit)
        print(variant, hit["length"], flush=True)
        results.append(hit)
    (out / "divergences.json").write_text(
        json.dumps(results, indent=2) + "\n", encoding="utf8"
    )
    print(f"{len(proofs)} proved window settings, {len(results)} replayed divergences")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, default=Path("build/results"))
    cli.add_argument("--native", type=Path)
    args = cli.parse_args()
    run(args.out)
    if args.native:
        record = evidence(args.native)
        print(record)
        (args.out / "native.json").write_text(
            json.dumps(record, indent=2) + "\n", encoding="utf8"
        )
