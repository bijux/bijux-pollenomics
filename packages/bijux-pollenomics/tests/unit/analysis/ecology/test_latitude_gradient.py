"""Exact finite gradient and shared-calibration controls."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.ecology.latitude_gradient import (
    gradient_bounds,
    independent_scale_witness,
)


def test_shared_scaling_nuisance_and_independent_confounding() -> None:
    result = gradient_bounds(
        F(1, 4), F(3, 4), scales=(F(1), F(4)), nuisance=F(0), error=F(0)
    )
    assert (result.lower, result.upper, result.status) == (
        F(1, 16),
        F(1, 4),
        "positive",
    )
    assert result.feasible_scales == (F(1), F(4))
    assert result.by_scale == ((F(1, 4), F(1, 4), F(1)), (F(1, 16), F(1, 16), F(4)))
    assert independent_scale_witness(F(1, 4), F(3, 4), F(1), F(4)) == F(-1, 32)
    result = gradient_bounds(
        F(1, 4), F(3, 4), scales=(F(1),), nuisance=F(3, 8), error=F(0)
    )
    assert (result.lower, result.upper, result.status) == (
        F(-1, 8),
        F(5, 8),
        "crosses_zero",
    )
    # At beta=-1/8, alpha=1/2 and nuisance=(-3/8,+3/8) reproduce both observations.
    assert F(1, 2) - F(-1, 8) - F(3, 8) == F(1, 4)
    assert F(1, 2) + F(-1, 8) + F(3, 8) == F(3, 4)


def test_error_clipping_and_infeasibility() -> None:
    result = gradient_bounds(
        F(1, 4), F(3, 4), scales=(F(1),), nuisance=F(1, 16), error=F(0)
    )
    assert (result.lower, result.upper) == (F(3, 16), F(5, 16))
    impossible = gradient_bounds(F(2), F(3), scales=(F(1),), nuisance=F(1), error=F(0))
    assert impossible.status == "infeasible" and impossible.lower is None
    assert gradient_bounds(
        F(0), F(1), scales=(F(1),), nuisance=F(0), error=F(1, 4)
    ).upper == F(1, 2)


def test_invalid_parameter_families_are_refused() -> None:
    for scales in ((), (F(0),), (F(1), F(1))):
        with pytest.raises(ValueError):
            gradient_bounds(F(0), F(1), scales=scales, nuisance=F(0), error=F(0))
    with pytest.raises(ValueError):
        gradient_bounds(F(0), F(1), scales=(F(1),), nuisance=F(-1), error=F(0))
    with pytest.raises(ValueError):
        independent_scale_witness(F(1), F(1), F(0), F(1))
