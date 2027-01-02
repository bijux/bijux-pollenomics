"""Joint witnesses for local and regional enrichment."""

from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.uncertainty.regional.enrichment import (
    State,
    cover_fraction,
    joint_response_state,
    paired_bounds,
)


def test_shared_calibration_does_not_mix_marginal_extrema() -> None:
    states = (
        joint_response_state(
            "low", "ppe-low", Q(1, 10), Q(1, 5), Q(1, 10), Q(2, 3), Q(1, 2)
        ),
        joint_response_state(
            "high", "ppe-high", Q(2, 5), Q(4, 5), Q(2, 5), Q(2, 3), Q(1, 2)
        ),
    )
    result = paired_bounds(states)
    assert result["ratio"] == ((Q(2), "high"), (Q(2), "low"))
    assert result["difference"] == ((Q(1, 10), "low"), (Q(2, 5), "high"))
    assert max(s.local for s in states) / min(s.regional for s in states) == 8
    assert all(s.local / s.regional != 8 for s in states)


def test_zero_denominator_refusal_and_physical_area_counterfactual() -> None:
    states = (State("zero", "shared", Q(1, 4), Q(0)),)
    assert paired_bounds(states)["ratio"] is None
    assert paired_bounds(states)["difference"] == ((Q(1, 4), "zero"),) * 2
    assert cover_fraction(Q(2), Q(4)) == Q(1, 2)
    assert cover_fraction(Q(2), Q(8)) == Q(1, 4)
    with pytest.raises(ValueError):
        cover_fraction(Q(0), Q(0))
    for bad in ((), (State("x", "", Q(1), Q(1)),), (states[0], states[0])):
        with pytest.raises(ValueError):
            paired_bounds(bad)


def test_boundary_and_unresolved_ratio_classification() -> None:
    equality = (State("equal", "shared", Q(1, 2), Q(1, 2)),)
    crossing = (
        State("below", "a", Q(1, 4), Q(1, 2)),
        State("above", "b", Q(3, 4), Q(1, 2)),
    )
    assert paired_bounds(equality)["classification"] == "always_equal_one"
    assert paired_bounds(crossing)["classification"] == "crossing_one"
    assert (
        paired_bounds((State("zero", "a", Q(1, 2), Q(0)),))["classification"]
        == "undefined"
    )
    assert (
        paired_bounds((State("above", "a", Q(1, 2), Q(1, 4)),))["classification"]
        == "always_above_one"
    )


def test_shared_calibration_refuses_incompatible_observation() -> None:
    with pytest.raises(ValueError, match="do not fit"):
        joint_response_state(
            "bad", "shared", Q(1, 10), Q(1, 5), Q(1, 10), Q(1, 2), Q(1, 2)
        )
    with pytest.raises(ValueError, match="positive exact calibration"):
        joint_response_state("bad", "shared", Q(0), Q(1, 5), Q(1, 10), Q(2, 3), Q(1, 2))
    boundary = (
        State("equal", "a", Q(1, 2), Q(1, 2)),
        State("above", "b", Q(3, 4), Q(1, 2)),
    )
    assert paired_bounds(boundary)["classification"] == "above_or_equal_one"
