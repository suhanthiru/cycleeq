"""Build or verify the offline trace player. No server or network required."""

from __future__ import annotations

import argparse
import base64
import csv
import json
import re
import subprocess
import sys
from pathlib import Path
from random import Random

from .checker import bounded, replay
from .concrete import VARIANTS
from .native import challenge
from .replay import replay as check_record

ROOT = Path(__file__).resolve().parents[1]
WASM = ROOT / "build" / "controller.wasm"
DEMO = ROOT / "demo"
HTML = ROOT / "docs" / "index.html"
RECORD = ROOT / "reference" / "demo-drop_and_late.csv"


def compile_wasm():
    WASM.parent.mkdir(exist_ok=True)
    exports = ("begin_trace", "run_sample", "streak", "low_bits", "high_bits")
    subprocess.run(
        [
            sys.executable,
            "-m",
            "ziglang",
            "cc",
            "-target",
            "wasm32-wasi",
            "-mexec-model=reactor",
            "-O2",
            "-std=c11",
            "-Ireference",
            "native/browser.c",
            "native/gate.c",
            "reference/chassis.c",
            "-Wl,--strip-all",
            *(f"-Wl,--export={f}" for f in exports),
            "-o",
            str(WASM),
        ],
        check=True,
        cwd=ROOT,
    )
    return base64.b64encode(WASM.read_bytes()).decode("ascii")


def traces():
    hits = json.loads(
        (ROOT / "results" / "divergences.json").read_text(encoding="utf8")
    )
    recovery = bounded("warm-reset", scenario="recovery")
    if recovery["status"] != "different" or recovery["length"] != 10:
        raise ValueError("the recovery witness changed")
    return [recovery, *hits]


def payload():
    check_record(RECORD)
    with RECORD.open(encoding="utf8") as f:
        record = [
            [
                float(row["request_Nm"]),
                float(row["command_Nm"]),
                int(row["health"]),
                int(row["reject_flags"]),
                float(row["frame_age_ms"]),
            ]
            for row in csv.DictReader(f)
        ]
    return {"variants": VARIANTS, "traces": traces(), "record": record}


def test(wasm):
    cases = traces()
    # Check each variant across the two 64-bit limbs, then all baseline windows.
    for window in range(1, 101):
        inputs = list(challenge(window, Random(73 * window)))
        for variant in VARIANTS if window in {1, 5, 63, 64, 65, 100} else VARIANTS[:1]:
            cases.append(
                {
                    "window": window,
                    "variant": variant,
                    "trace": replay(inputs, window, variant),
                }
            )
    msg = json.dumps(
        {"wasm": wasm, "cases": cases, "variants": VARIANTS}, separators=(",", ":")
    )
    subprocess.run(
        ["node", str(DEMO / "check.cjs")],
        input=msg,
        encoding="utf8",
        check=True,
        cwd=ROOT,
    )


def render(wasm):
    replacements = {
        "@@WASM@@": wasm,
        "@@DATA@@": json.dumps(payload(), separators=(",", ":")),
        **{
            f"@@{f}@@": (DEMO / f).read_text(encoding="utf8")
            for f in ("style.css", "runtime.js", "player.js")
        },
    }
    template = (DEMO / "template.html").read_text(encoding="utf8")
    for k, v in replacements.items():
        if template.count(k) != 1:
            raise ValueError("Invalid placeholder: " + k)
        template = template.replace(k, v)
    return template


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--check",
        action="store_true",
        help="replay the distributed module and compare the page with its sources",
    )
    p.add_argument(
        "--compile",
        action="store_true",
        help="build a fresh module with ziglang before checking",
    )
    args = p.parse_args()
    if args.compile:
        test(compile_wasm())
    if args.check:
        html = HTML.read_text(encoding="utf8")
        embedded = re.search(r'const BINARY = "([A-Za-z0-9/+=]+)"', html)
        if not embedded or render(embedded[1]) != html:
            raise ValueError("Rebuild the page using python -m cycleeq.web --compile")
        test(embedded[1])
    else:
        wasm = base64.b64encode(WASM.read_bytes()).decode("ascii")
        HTML.parent.mkdir(exist_ok=True)
        HTML.write_text(render(wasm), encoding="utf8", newline="\n")
        print(HTML)


if __name__ == "__main__":
    main()
