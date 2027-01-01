"""Independently compare tile bounds with exact changed means."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.spatial_certificates.tile_error import (
    simplification_error_bound,
    weighted_mean,
)


def test_value_area_and_joint_changes_are_bounded() -> None:
    areas, values = (F(2), F(1)), (F(1, 4), F(3, 4))
    baseline = weighted_mean(areas, values)
    assert simplification_error_bound(areas, values, (F(0), F(0)), (F(0), F(0))) == 0
    for da, dv in (
        ((F(0), F(0)), (F(1, 10), F(0))),
        ((F(1, 2), F(0)), (F(0), F(0))),
        ((F(1, 2), F(0)), (F(1, 10), F(0))),
    ):
        changed_areas = tuple(a + delta for a, delta in zip(areas, da, strict=True))
        changed_values = tuple(v + delta for v, delta in zip(values, dv, strict=True))
        actual = abs(weighted_mean(changed_areas, changed_values) - baseline)
        assert actual <= simplification_error_bound(areas, values, da, dv)


def test_denominator_and_support_are_refused_when_unqualified() -> None:
    with pytest.raises(ValueError, match="positive lower bound"):
        simplification_error_bound((F(1),), (F(1, 2),), (F(1),), (F(0),))
    with pytest.raises(ValueError):
        weighted_mean((F(1),), (F(2),))
