"""Exact global radius and paired-response controls."""

from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.uncertainty.regional.precision import (
    local_regional_margin,
    national_change,
    physical_change,
    radius_bounds,
    scientific_metric,
    supported_change,
    transport_response,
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
    assert transport_response(Q(0)) == 1
    assert transport_response(Q(1)) == Q(3, 2)
    assert physical_change(Q(0)) == Q(1, 2)
    assert physical_change(Q(1)) == 0
    assert physical_change(Q(5, 4)) == Q(-9, 32)
    with pytest.raises(ValueError, match="supported domain"):
        physical_change(Q(2))


def test_changing_evidence_or_nonnested_families_need_not_nest_bounds() -> None:
    smaller_family = (national_change(Q(0), Q(0)), national_change(Q(1, 2), Q(1, 2)))
    larger_radius_but_changed_family = (national_change(Q(0), Q(0)),)
    assert min(smaller_family) == Q(1, 4)
    assert min(larger_radius_but_changed_family) == Q(1, 2)
    assert physical_change(Q(101, 100)) < 0
    assert physical_change(Q(1001, 1000)) < 0
    assert abs(physical_change(Q(1001, 1000))) < abs(physical_change(Q(101, 100)))


def test_four_axis_metric_and_fixed_chronology_geometry() -> None:
    assert scientific_metric(Q(1, 10), Q(1, 5), Q(50), Q(1, 4)) == Q(1, 2)
    assert supported_change(Q(1, 2), Q(1, 2), Q(0), Q(0)) == Q(1, 4)
    with pytest.raises(ValueError, match="fixed"):
        supported_change(Q(0), Q(0), Q(1), Q(0))
    with pytest.raises(ValueError, match="fixed"):
        supported_change(Q(0), Q(0), Q(0), Q(1, 10))
