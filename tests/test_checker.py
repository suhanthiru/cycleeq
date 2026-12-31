import pytest
import z3

from cycleeq.checker import bounded, induct, replay
from cycleeq.concrete import VARIANTS, Sample

LENGTHS = {
    "early": 4,
    "late": 5,
    "warm-reset": 5,
    "hold": 6,
    "rebase": 2,
    "unsigned": 2,
    "duplicate": 2,
    "half-range": 2,
    "equal-time": 2,
    "mask-order": 2,
}


def test_induction_and_bmc_have_distinct_statuses():
    assert bounded(bound=15)["status"] == "bounded"
    for n in [1, 2, 5, 7, 8, 32, 65, 100]:
        p = induct(window=n)
        assert p["status"] == "proved"
        assert p["obligations"] == {
            "initial": "unsat",
            "outputs": "unsat",
            "preserved": "unsat",
            "nonempty": "sat",
        }


@pytest.mark.parametrize("variant", VARIANTS[1:])
def test_shortest_counterexample_and_one_step_proof_failure(variant):
    assert induct(variant)["status"] == "not_inductive"
    length = LENGTHS[variant]
    result = bounded(variant, bound=length)
    assert result["length"] == length
    assert bounded(variant, bound=length - 1)["status"] == "bounded"
    frames = [Sample(**row["input"]) for row in result["trace"]]
    assert replay(frames, 5, variant) == result["trace"]
    assert result["trace"][-1]["different"]


def test_recovery_only():
    result = bounded("warm-reset", scenario="recovery")
    assert result["length"] == 10
    assert result["trace"][-1]["left"] == ["DEGRADED", 0]
    assert result["trace"][-1]["right"] == ["ACTIVE", 0]
    assert bounded("unsigned", scenario="recovery")["status"] == "bounded"


def test_exported_queries_recheck_without_python_model(tmp_path):
    bounded("late", export=tmp_path)
    induct(export=tmp_path)
    files = list(tmp_path.glob("*.smt2"))
    assert len(files) == 9
    for path in files:
        solver = z3.Solver()
        solver.from_file(str(path))
        expected = z3.sat if path.stem in ("nonempty", "depth-005") else z3.unsat
        assert solver.check() == expected


def test_unknown_is_not_success(monkeypatch):
    monkeypatch.setattr(z3.Solver, "check", lambda self, *args: z3.unknown)
    assert bounded()["status"] == "unknown"
    assert induct()["status"] == "unknown"


def test_boundary_cases_and_invalid_modes():
    assert induct("early", window=1)["status"] == "proved"
    for kw in [
        {"bound": 0},
        {"window": 0},
        {"scenario": "bad"},
        {"variant": "unknown"},
        {"timeout_ms": 0},
    ]:
        with pytest.raises(ValueError):
            bounded(**kw)
