from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from cycleeq.concrete import HALF, ORDER, WORD, Health, Reference, Register, Sample
from cycleeq.replay import replay

TRACE = Path(__file__).parents[1] / "reference" / "demo-drop_and_late.csv"


def test_recorded_recovery():
    assert replay(TRACE) == {
        "samples": 600,
        "changes": [[4, 0.04, "ACTIVE"], [170, 1.7, "DEGRADED"], [196, 1.96, "ACTIVE"]],
    }
    with pytest.raises(ValueError, match="sample 3"):
        replay(TRACE, 4)


def test_dropped_samples_do_not_rebase():
    state, output = Reference().step(Sample(WORD - 1, 1), 2)
    assert output.health == Health.WAITING
    for seq, stamp, missing, flags in [
        (0, 2, True, 1),
        (HALF - 1, 3, False, ORDER),
        (0, 1, False, ORDER),
        (WORD - 1, 5, True, ORDER | 1),
    ]:
        state, output = state.step(Sample(seq, stamp, missing), 2)
        assert output.rejects == flags
        assert state.last == Sample(WORD - 1, 1)
    state, output = state.step(Sample(0, 6), 2)
    assert output.health == Health.DEGRADED
    state, output = state.step(Sample(1, 7), 2)
    assert output.enabled


@given(
    st.integers(1, 100),
    st.lists(
        st.tuples(st.integers(0, WORD - 1), st.integers(0, 3), st.booleans()),
        max_size=80,
    ),
)
def test_register_agrees(window, events):
    ref, reg = Reference(), Register()
    for t, (seq, age, missing) in enumerate(events, 4):
        f = Sample(seq, t - age, missing)
        ref, a = ref.step(f, window)
        reg, b = reg.step(f, window)
        assert a == b
        assert reg.bits == 2**ref.streak - 1
        assert reg.saved == ref.last


@pytest.mark.parametrize("n", [0, 101, -1, 1.5, True])
def test_window_rejected(n):
    with pytest.raises(ValueError):
        Reference().step(Sample(0, 0), n)
