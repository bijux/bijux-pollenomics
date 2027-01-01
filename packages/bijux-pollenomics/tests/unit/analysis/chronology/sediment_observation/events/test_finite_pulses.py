from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.chronology.sediment_observation.events.finite_pulses import (
    Pulse,
    Scenario,
    profile,
    separation,
)


def test_two_events_hidden_or_separated_on_same_samples() -> None:
    kernel = ((Q(0), Q(1)),)
    broad = Scenario((Pulse(Q(0), Q(3), Q(1)),), Q(1), kernel)
    narrow = Scenario((Pulse(Q(0), Q(1), Q(1)),), Q(1), kernel)
    two = Scenario((Pulse(Q(0), Q(1), Q(1)), Pulse(Q(2), Q(3), Q(1))), Q(1), kernel)
    depths = (Q(1, 2), Q(5, 2))
    assert profile(broad, depths) == profile(two, depths) == (Q(1), Q(1))
    assert profile(narrow, depths) == (Q(1), Q(0))
    assert separation((broad, narrow), (two,), depths) == 0
    assert separation((narrow,), (two,), depths) == 1
    assert profile(broad, (Q(3, 2),)) != profile(two, (Q(3, 2),))


def test_zero_amplitude_mixing_and_refusals() -> None:
    signal = Scenario(
        (Pulse(Q(0), Q(1), Q(1)), Pulse(Q(2), Q(3), Q(0))),
        Q(1),
        ((Q(0), Q(1, 2)), (Q(1), Q(1, 2))),
    )
    assert profile(signal, (Q(1, 2), Q(3, 2))) == (Q(1, 2), Q(1, 2))
    with pytest.raises(ValueError):
        separation((), (signal,), (Q(1),))
    with pytest.raises(ValueError):
        profile(Scenario(signal.pulses, Q(0), signal.kernel), (Q(1),))


def test_model_specific_detectable_duration_and_joint_clock() -> None:
    from bijux_pollenomics.analysis.chronology.sediment_observation.events.finite_pulses import (
        minimum_detectable_duration,
    )

    kernel = ((Q(0), Q(1)),)
    null = Scenario((Pulse(Q(0), Q(1), Q(0)),), Q(1), kernel)
    visible = Scenario((Pulse(Q(0), Q(1), Q(1)),), Q(1), kernel)
    hidden = Scenario((Pulse(Q(2), Q(3), Q(1)),), Q(1), kernel)
    assert minimum_detectable_duration(
        (null,), (hidden, visible), (Q(1, 2),), Q(1, 4)
    ) == (Q(1), 1)
    assert minimum_detectable_duration((null,), (hidden,), (Q(1, 2),), Q(1, 4)) is None
    clock_changed = Scenario(visible.pulses, Q(2), kernel)
    assert profile(visible, (Q(1, 2),)) == (Q(1),)
    assert profile(clock_changed, (Q(1, 2),)) == (Q(0),)


def test_nonzero_small_pulse_can_be_hidden_by_bounded_error() -> None:
    kernel = ((Q(0), Q(1)),)
    null = Scenario((Pulse(Q(0), Q(1), Q(0)),), Q(1), kernel)
    small = Scenario((Pulse(Q(0), Q(1), Q(1, 10)),), Q(1), kernel)
    assert separation((null,), (small,), (Q(1, 2),)) == Q(1, 10)
    assert Q(1, 10) <= 2 * Q(1, 10)
    assert profile(small, (Q(2),)) == (Q(0),)
