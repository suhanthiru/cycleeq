"""Check equivalence of two control gates."""

import argparse
import json
from pathlib import Path

from .checker import bounded, induct
from .concrete import VARIANTS
from .replay import replay


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="mode", required=True)
    for mode in ("bmc", "prove", "replay"):
        p = sub.add_parser(mode)
        p.add_argument("--window", type=int, default=5)
        if mode == "replay":
            p.add_argument("csv", type=Path)
            continue
        p.add_argument("variant", choices=VARIANTS, nargs="?", default="register")
        p.add_argument("--timeout-ms", type=int, default=5000)
        p.add_argument(
            "--export",
            type=Path,
            help="directory for independently runnable SMT-LIB queries",
        )
        if mode == "bmc":
            p.add_argument("--bound", type=int, default=12)
            p.add_argument("--scenario", choices=("any", "recovery"), default="any")
    args = vars(cli.parse_args())
    mode = args.pop("mode")
    try:
        if mode == "replay":
            result = replay(args["csv"], args["window"])
        else:
            result = (bounded if mode == "bmc" else induct)(**args)
    except (ValueError, OSError) as exc:
        cli.error(str(exc))
    print(json.dumps(result, indent=2))
    return {"different": 1, "unknown": 2, "not_inductive": 3}.get(
        result.get("status"), 0
    )


if __name__ == "__main__":
    raise SystemExit(main())
