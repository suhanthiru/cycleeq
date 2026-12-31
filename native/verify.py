"""Check a relational C induction step and demand a failing negative control."""

import argparse
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def check(variant):
    command = [
        "cbmc",
        "native/induction.c",
        "native/gate.c",
        "native/chassis_proof.c",
        "-I",
        "reference",
        "-I",
        "native",
        "--c11",
        "--unwind",
        "6",
        "--unwinding-assertions",
        "--slice-formula",
        "--drop-unused-functions",
        "-DCYCLE_VARIANT=" + variant,
    ]
    proc = subprocess.run(
        command, cwd=ROOT, capture_output=True, text=True, timeout=180, check=False
    )
    lines = proc.stdout.splitlines()
    properties = [
        l for l in lines if re.match(r"^\[(main|related|tan)\.assertion\.", l)
    ]
    summary = [l for l in lines if l.startswith("** ") and " failed " in l]
    if variant == "BASE":
        ok = (
            proc.returncode == 0
            and "VERIFICATION SUCCESSFUL" in lines
            and len(properties) >= 15
            and all(l.endswith("SUCCESS") for l in properties)
        )
    else:
        ok = (
            proc.returncode == 10
            and "VERIFICATION FAILED" in lines
            and any(
                "x.health == y.health" in line and line.endswith("FAILURE")
                for line in properties
            )
        )
    if not ok:
        raise RuntimeError(
            proc.stderr
            + "\n"
            + "\n".join(
                [line for line in lines if "FAILURE" in line or "error" in line]
                + properties
                + lines[-3:]
            )
        )
    return {
        "variant": variant,
        "invocation": command,
        "summary": summary,
        "obligations": properties,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("build/cbmc.json"))
    args = parser.parse_args()
    version = subprocess.check_output(["cbmc", "--version"], text=True).strip()
    results = [check(v) for v in ["BASE", "EARLY"]]
    args.out.parent.mkdir(exist_ok=True, parents=True)
    args.out.write_text(
        json.dumps({"version": version, "results": results}, indent=2) + "\n",
        encoding="utf8",
    )
    for record in results:
        print(record["variant"], *record["summary"])


if __name__ == "__main__":
    main()
