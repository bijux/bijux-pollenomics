"""Exact synthetic moving-shape extrema and fixed-area controls."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.inverse_certificates.spatial.shape_extrema import (
    ellipse_family_bounds,
    ellipse_mean,
    family_ellipse_mean,
    interval_extrema,
    restricted_interval_mean_bounds,
)


def test_fixed_area_bathtub_and_restricted_family() -> None:
    assert interval_extrema(F(1, 2)) == (F(1, 8), F(3, 8))
    assert interval_extrema(F(0)) == (0, 0)
    # The allowed interval shifts cannot reach the global upper response 3/4.
    assert restricted_interval_mean_bounds(F(0), F(1, 4), F(1, 2)) == (F(1, 4), F(1, 2))
    with pytest.raises(ValueError):
        interval_extrema(F(3, 2))
    with pytest.raises(ValueError):
        restricted_interval_mean_bounds(F(0), F(3, 4), F(1, 2))


def test_continuous_ellipse_family_extrema_and_perturbation() -> None:
    assert ellipse_family_bounds((F(1), F(2)), (F(1), F(2))) == (F(1, 2), F(2))
    assert ellipse_mean(F(1), F(1)) == F(1, 2)
    assert family_ellipse_mean(F(1), F(2), (F(1), F(2)), (F(1), F(2))) == F(5, 4)
    with pytest.raises(ValueError, match="outside"):
        family_ellipse_mean(F(1), F(3), (F(1), F(2)), (F(1), F(2)))
    assert ellipse_mean(F(2), F(2)) == 2
    with pytest.raises(ValueError):
        ellipse_mean(F(0), F(1))
    with pytest.raises(ValueError):
        ellipse_family_bounds((F(2), F(1)), (F(1), F(2)))
