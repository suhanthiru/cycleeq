import json
from pathlib import Path

from cycleeq.checker import replay
from cycleeq.concrete import VARIANTS, Sample
from cycleeq.native import challenge

ROOT = Path(__file__).parents[1]


def test_published_traces_replay():
    results = json.loads((ROOT / "results/divergences.json").read_text())
    assert {r["variant"] for r in results} == set(VARIANTS[1:])
    for trial in results:
        frames = [Sample(**r["input"]) for r in trial["trace"]]
        assert len(frames) == trial["length"]
        for i, s in enumerate(frames):
            assert 0 <= i + 4 - s.stamp <= 3
        assert replay(frames, trial["window"], trial["variant"]) == trial["trace"]
        assert trial["trace"][-1]["different"]


def test_published_dimensions():
    from random import Random

    results = json.loads((ROOT / "results/induction.json").read_text())
    assert [x["window"] for x in results] == list(range(1, 101))
    assert all(r["status"] == "proved" for r in results)
    record = json.loads((ROOT / "results/native.json").read_text())
    samples = 4 * sum(len(list(challenge(n, Random(n)))) for n in range(1, 101))
    assert record["register"]["samples"] == samples
