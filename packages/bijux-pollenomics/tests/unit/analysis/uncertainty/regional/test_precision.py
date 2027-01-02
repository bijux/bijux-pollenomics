"""Exact global radius and paired-response controls."""

from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.uncertainty.regional.precision import (
    local_regional_margin,
    national_change,
    physical_change,
    radius_bounds,
)


def test_nested_joint_precision_and_strict_boundary() -> None:
    assert radius_bounds(Q(0)) == (Q(1, 2), Q(1, 2))
    assert radius_bounds(Q(1, 2)) == (Q(1, 4), Q(1, 2))
    assert radius_bounds(Q(7, 10))[0] == Q(1, 100)
    assert radius_bounds(Q(71, 100))[0] == Q(-41, 10000)
    assert national_change(Q(71, 100), Q(71, 100)) == Q(-41, 10000)
    assert radius_bounds(Q(1)) == (Q(-1, 2), Q(1, 2))
    with pytest.raises(ValueError, match="radius"):
        radius_bounds(Q(3, 2))
    with pytest.raises(ValueError, match="supported domain"):
        national_change(Q(2), Q(0))


def test_shared_ppe_and_physical_reversal_witnesses() -> None:
    assert local_regional_margin(Q(0)) == Q(1, 2)
    assert local_regional_margin(Q(1, 2)) == Q(3, 8)
    assert local_regional_margin(Q(1)) == 0
    assert physical_change(Q(0)) == Q(1, 2)
    assert physical_change(Q(1)) == 0
    assert physical_change(Q(5, 4)) == Q(-9, 32)
    with pytest.raises(ValueError, match="supported domain"):
        physical_change(Q(2))
