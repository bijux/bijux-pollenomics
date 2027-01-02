"""Exact support inversion retains dependence and strict boundaries."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.uncertainty.excursion.joint_change import (
    SpatialState,
    joint_region,
    universally_exceeds,
)


def test_joint_coverage_and_positive_area_are_simultaneous() -> None:
    areas = (F(1, 10), F(9, 10))
    states = (
        SpatialState(
            "gain", (F(1), -F(1, 18)), (("shared", F(1, 2)), ("gain", F(1, 2)))
        ),
        SpatialState("zero", (F(0), F(0)), (("shared", F(1, 2)), ("zero", F(1, 2)))),
        SpatialState("loss", (-F(1), F(0)), (("shared", F(1, 2)), ("loss", F(1, 2)))),
    )
    inner, outer, region = joint_region(areas, states, "shared")
    assert inner == ()
    assert outer == ("cell-0",)
    assert region == ((F(1, 20), F(1, 10)), (F(0), F(0)), (-F(1, 10), F(0)))
    assert not universally_exceeds(region, F(0), F(0))
    _, _, gain_region = joint_region(areas, states, "gain")
    assert universally_exceeds(gain_region, F(0), F(0))
    assert not universally_exceeds(gain_region, F(1, 20), F(0))
    for state in states:
        assert sum((prob for _, prob in state.law), F(0)) == 1
        for outcome, _ in state.law:
            inside, outside, pairs = joint_region(areas, states, outcome)
            actual = {f"cell-{i}" for i, v in enumerate(state.change) if v > 0}
            assert set(inside) <= actual <= set(outside)
            q = sum((a * v for a, v in zip(areas, state.change, strict=True)), F(0))
            positive_area = sum(
                (a for a, v in zip(areas, state.change, strict=True) if v > 0), F(0)
            )
            assert (q, positive_area) in pairs


def test_invalid_support_is_refused() -> None:
    state = SpatialState("a", (F(0),), (("seen", F(1)),))
    with pytest.raises(ValueError, match="positive exact"):
        joint_region((F(0),), (state,), "seen")
    with pytest.raises(ValueError, match="no support"):
        joint_region((F(1),), (state,), "absent")
    with pytest.raises(ValueError, match="law is invalid"):
        joint_region(
            (F(1),), (SpatialState("a", (F(0),), (("seen", F(1, 2)),)),), "seen"
        )
    with pytest.raises(ValueError, match="nonempty"):
        universally_exceeds((), F(0), F(0))
