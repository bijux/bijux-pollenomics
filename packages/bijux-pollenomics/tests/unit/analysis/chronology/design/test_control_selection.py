"""Joint observation laws retain calibration and material-design constraints."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.chronology.design.control_selection import (
    Control,
    Law,
    optimize_controls,
)


def test_informative_depth_and_minimum_cost() -> None:
    controls = (
        Control("depth-a", F(1), F(2), True),
        Control("depth-b", F(2), F(1), True),
        Control("unavailable", F(3), F(0), False),
    )
    first = (
        Law(
            "curve-a",
            (((False, False, False), F(1, 2)), ((False, True, False), F(1, 2))),
        ),
        Law("curve-b", (((False, False, False), F(1)),)),
    )
    second = (
        Law("curve-a", (((True, False, True), F(1, 2)), ((True, True, True), F(1, 2)))),
        Law("curve-b", (((True, False, True), F(1)),)),
    )
    optimum, minimum = optimize_controls(controls, first, second, F(2), F(1))
    assert optimum[0].separation == 1
    assert minimum[0].controls == ("depth-a",) and minimum[0].cost == 2
    assert all("unavailable" not in design.controls for design in optimum + minimum)
    limited, _ = optimize_controls(controls, first, second, F(1), F(1))
    assert {d.controls for d in limited} == {(), ("depth-b",)}
    assert all(d.separation == 0 for d in limited)


def test_overlapping_hypotheses_and_inconsistent_nuisance() -> None:
    control = (Control("d", F(1), F(1), True),)
    law = (Law("curve", (((False,), F(1)),)),)
    optimum, minimum = optimize_controls(control, law, law, F(1), F(1, 2))
    assert all(d.separation == 0 for d in optimum) and minimum == ()
    with pytest.raises(ValueError, match="same declared nuisance"):
        optimize_controls(
            control, law, (Law("other", (((False,), F(1)),)),), F(1), F(1)
        )
    with pytest.raises(ValueError, match="probabilities"):
        optimize_controls(
            control, law, (Law("curve", (((False,), F(1, 2)),)),), F(1), F(1)
        )


def test_shared_calibration_is_not_independently_reassigned() -> None:
    control = (Control("d", F(1), F(1), True),)
    first = (Law("curve-a", (((False,), F(1)),)), Law("curve-b", (((True,), F(1)),)))
    second = (Law("curve-a", (((True,), F(1)),)), Law("curve-b", (((False,), F(1)),)))
    optimum, minimum = optimize_controls(control, first, second, F(1), F(1))
    assert optimum[0].separation == 1 and minimum[0].controls == ("d",)
    # Cross-pairing the two calibration identities would incorrectly give TV=0.


def test_hiatus_slowdown_and_event_order_design() -> None:
    from bijux_pollenomics.analysis.chronology.design.control_selection import (
        thresholded_age_law,
    )

    controls = (Control("one", F(1), F(2), True), Control("two", F(2), F(1), True))
    # A unit age jump below depth 1/2 contrasts with continuous 3/2*d.
    hiatus_ages = tuple(c.depth + (1 if c.depth > F(1, 2) else 0) for c in controls)
    slow_ages = tuple(F(3, 2) * c.depth for c in controls)
    assert hiatus_ages == (F(2), F(3)) and slow_ages == (F(3, 2), F(3))
    reference = F(7, 4)
    assert hiatus_ages[0] > reference > slow_ages[0]
    cutoff = (reference, F(5, 2))
    offset = ((F(-1, 8), F(1, 2)), (F(1, 8), F(1, 2)))
    first = (thresholded_age_law("shared-curve", hiatus_ages, cutoff, offset),)
    second = (thresholded_age_law("shared-curve", slow_ages, cutoff, offset),)
    best, minimum = optimize_controls(controls, first, second, F(2), F(1))
    assert best[0].controls == ("one",) and best[0].separation == 1
    assert minimum[0].controls == ("one",) and minimum[0].cost == 2
    assert first[0].outcomes == (((True, True), F(1)),)
    assert second[0].outcomes == (((False, True), F(1)),)


def test_shared_offset_creates_cross_depth_dependence() -> None:
    from bijux_pollenomics.analysis.chronology.design.control_selection import (
        thresholded_age_law,
    )

    offsets = ((F(-1, 8), F(1, 2)), (F(1, 8), F(1, 2)))
    law = thresholded_age_law("shared-curve", (F(2), F(2)), (F(2), F(2)), offsets)
    assert law.outcomes == (((False, False), F(1, 2)), ((True, True), F(1, 2)))
