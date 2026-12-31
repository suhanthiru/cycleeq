import json
from pathlib import Path

import pytest

from cycleeq.crosscheck import solve, unmerged


def test_fresh_check_agrees_with_incremental_minimum():
    depths, frames = unmerged("warm-reset", 12)
    assert depths == ["unsat"] * 4 + ["sat"]
    assert frames[0].missing
    assert unmerged("register", 6) == (["unsat"] * 6, [])


def test_empty_and_duplicate_results_are_errors():
    source = "(set-logic QF_BV)\n"
    with pytest.raises(ValueError):
        solve(source)
    with pytest.raises(RuntimeError):
        solve(source + "(check-sat)\n(check-sat)")


def test_fresh_parsers_reuse_the_symbol_at_different_widths():
    # Exercise both exact model decoding and bit widths above 64 bits.
    for width in [*range(1, 101), 100, 65, 1, 32, 7, 2]:
        maximum = (1 << width) - 1
        query = (
            "(set-logic QF_BV)\n"
            f"(declare-fun bits () (_ BitVec {width}))\n"
            f"(assert (= bits (bvnot (_ bv0 {width}))))\n"
            "(check-sat)\n"
        )
        assert solve(query) == ("sat", {"bits": maximum})


def test_archived_minima():
    folder = Path(__file__).parents[1] / "results"
    summary = json.loads((folder / "crosscheck.json").read_text())
    hits = json.loads((folder / "divergences.json").read_text())
    assert summary["induction"] == {"sat": 100, "unsat": 300}
    assert [r["minimum"] for r in summary["distinctions"]] == [
        h["length"] for h in hits
    ] + [10]
    assert summary["fresh_bmc_queries"] == summary["native_replay"]["samples"] == 42
