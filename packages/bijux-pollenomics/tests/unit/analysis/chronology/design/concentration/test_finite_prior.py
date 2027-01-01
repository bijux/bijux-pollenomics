from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.chronology.design.concentration.finite_prior import (
    age,
    separates,
)


def test_unsampled_interval_and_interior_control() -> None:
    outside = (Q(0), Q(1, 4), Q(3, 4), Q(1))
    assert not separates(outside)
    assert age(Q(1, 2), 1) - age(Q(1, 2), 0) == Q(1, 8)
    assert separates((*outside, Q(1, 2)))
    assert age(Q(1), 1) == 1


def test_invalid_design_and_candidate_refused() -> None:
    with pytest.raises(ValueError):
        separates(())
    with pytest.raises(ValueError):
        age(Q(2), 0)
    with pytest.raises(ValueError):
        age(Q(1, 2), 2)


def test_every_control_is_validated_even_after_separation() -> None:
    with pytest.raises(ValueError):
        separates((Q(1, 2), Q(2)))
