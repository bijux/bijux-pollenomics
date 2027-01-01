"""Finite joint-sector controls do not assert a historical wind field."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.inverse_certificates.spatial.directional_covariance import (
    Annulus,
    Sector,
    compare_angular_means,
)


def test_joint_direction_and_reversal_have_same_margins() -> None:
    aligned = Annulus(F(2), (Sector(F(1, 2), F(1), F(2)), Sector(F(1, 2), F(0), F(0))))
    reversed_ = Annulus(
        F(2), (Sector(F(1, 2), F(1), F(0)), Sector(F(1, 2), F(0), F(2)))
    )
    first, second = (
        compare_angular_means((aligned,)),
        compare_angular_means((reversed_,)),
    )
    assert (first.joint, first.separate, first.difference) == (F(2), F(1), F(1))
    assert (second.joint, second.separate, second.difference) == (F(0), F(1), -F(1))
    assert first.difference**2 == first.squared_bound
    assert second.difference**2 == second.squared_bound


def test_zero_covariance_does_not_require_constant_fields() -> None:
    sectors = tuple(
        Sector(F(1, 4), v, k)
        for v, k in ((F(0), F(0)), (F(0), F(2)), (F(1), F(0)), (F(1), F(2)))
    )
    result = compare_angular_means((Annulus(F(3), sectors),))
    assert result.difference == 0
    assert result.squared_bound > 0


def test_multiple_annuli_obey_combined_variance_bound() -> None:
    first = Annulus(F(2), (Sector(F(1, 2), F(1), F(3)), Sector(F(1, 2), F(0), F(1))))
    second = Annulus(F(1), (Sector(F(1, 3), F(0), F(2)), Sector(F(2, 3), F(1), F(0))))
    result = compare_angular_means((first, second))
    assert result.difference == F(5, 9)
    assert result.difference**2 <= result.squared_bound


def test_incomplete_or_invalid_inputs_refuse() -> None:
    with pytest.raises(ValueError):
        Annulus(F(1), (Sector(F(1, 2), F(1), F(1)),))
    with pytest.raises(ValueError):
        Sector(F(1), F(2), F(1))
    with pytest.raises(ValueError):
        Sector(F(1), F(1), F(-1))
    with pytest.raises(ValueError):
        compare_angular_means(())
