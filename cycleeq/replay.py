"""Check a recorded SIL trace using only the logged rejection masks."""

import argparse
import csv
import json
from pathlib import Path

from .concrete import Health, Reference


def replay(path: Path, window: int = 5) -> dict:
    state = Reference()
    changes = []
    rows = 0
    with path.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            before = state.health
            state = state.advance(int(row["reject_flags"]), window)
            if int(row["health"]) != state.health:
                raise ValueError(f"health mismatch at sample {rows}")
            if state.health != Health.ACTIVE:
                for field in (
                    "command_Nm",
                    "command_fl_Nm",
                    "command_fr_Nm",
                    "command_rl_Nm",
                    "command_rr_Nm",
                ):
                    if float(row[field]) != 0.0:
                        raise ValueError(
                            f"{field} is nonzero while inhibited at sample {rows}"
                        )
            if before != state.health:
                changes.append([rows, float(row["time_s"]), state.health.name])
            rows += 1
    if not rows:
        raise ValueError("empty replay")
    return {"samples": rows, "changes": changes}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--window", type=int, default=5)
    args = parser.parse_args()
    print(json.dumps(replay(args.csv, args.window), indent=2))
