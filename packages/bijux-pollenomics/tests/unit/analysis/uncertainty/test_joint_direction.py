"""Joint direction witnesses cannot mix independent marginal extrema."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.uncertainty.joint_direction import (
    JointTrend,
    opposite_direction,
)


def test_joint_witnesses_and_zero() -> None:
    same = (JointTrend("positive", F(1), F(1)), JointTrend("negative", F(-1), F(-1)))
    assert opposite_direction(same).status == "impossible"
    opposite = JointTrend("opposite", F(1), F(-1))
    assert opposite_direction((opposite,)).status == "required"
    mixed = opposite_direction((same[0], opposite, JointTrend("zero", F(0), F(-1))))
    assert (mixed.status, mixed.opposite_witness, mixed.nonopposite_witness) == (
        "possible",
        "opposite",
        "positive",
    )


def test_missing_and_duplicate_owners_are_not_silent() -> None:
    incomplete = opposite_direction(
        (JointTrend("a", F(1), F(1)), JointTrend("b", None, F(-1)))
    )
    assert incomplete.status == "unresolved" and incomplete.missing == ("b",)
    with pytest.raises(ValueError):
        opposite_direction(())
    with pytest.raises(ValueError):
        opposite_direction((JointTrend("a", F(1), F(1)),) * 2)
