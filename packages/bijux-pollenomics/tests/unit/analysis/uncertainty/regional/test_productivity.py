"""Exact witnesses for correlated PPE and nested drift."""

from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.uncertainty.regional.productivity import (
    change_bounds_for_drift,
    correlated_and_box_bounds,
    cover_from_pollen,
)


def test_correlated_diagonal_is_strictly_narrower_than_independent_box() -> None:
    correlated, box = correlated_and_box_bounds(Q(1, 2))
    assert correlated == (Q(1, 2), Q(1, 2))
    assert box == (Q(1, 3), Q(2, 3))
    assert cover_from_pollen(Q(1, 2), Q(2), Q(1)) == box[0]
    assert cover_from_pollen(Q(1, 2), Q(1), Q(2)) == box[1]
    assert all(
        cover_from_pollen(Q(1, 2), k, k) == Q(1, 2) for k in (Q(1), Q(3, 2), Q(2))
    )
    with pytest.raises(ValueError, match="positive"):
        cover_from_pollen(Q(1, 2), Q(0), Q(1))
    with pytest.raises(ValueError, match="normalized"):
        cover_from_pollen(Q(3, 2), Q(1), Q(1))


def test_nested_drift_first_admits_zero_change_at_unit_budget() -> None:
    assert change_bounds_for_drift(Q(0)) == (Q(1, 6), Q(1, 6))
    assert change_bounds_for_drift(Q(1, 2)) == (Q(1, 14), Q(1, 6))
    assert change_bounds_for_drift(Q(1)) == (Q(0), Q(1, 6))
    assert cover_from_pollen(Q(2, 3), Q(2), Q(1)) == Q(1, 2)
    for invalid in (Q(-1), Q(2), 0.5):
        with pytest.raises(ValueError):
            change_bounds_for_drift(invalid)  # type: ignore[arg-type]
