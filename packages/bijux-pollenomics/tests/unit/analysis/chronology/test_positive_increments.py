"""Conditional moments for a synthetic positive-increment chronology."""

from fractions import Fraction as F
from math import e, sqrt

import pytest

from bijux_pollenomics.analysis.chronology.positive_increments import (
    positive_increment_moments,
)


@pytest.mark.parametrize("cross", [F(-1), F(-1, 2), F(0), F(1, 2), F(1)])
def test_joint_increment_and_cumulative_covariance(cross: F) -> None:
    result = positive_increment_moments(
        (F(0), F(0)),
        ((F(1), cross), (cross, F(1))),
        initial_age=F(10),
        initial_variance=F(3),
    )
    variance = e * (e - 1)
    cross_covariance = e * (e ** float(cross) - 1)
    assert result.increment_mean == pytest.approx((sqrt(e), sqrt(e)))
    assert result.increment_covariance[0][0] == pytest.approx(variance)
    assert result.increment_covariance[0][1] == pytest.approx(cross_covariance)
    assert result.age_mean == pytest.approx((10, 10 + sqrt(e), 10 + 2 * sqrt(e)))
    assert result.age_covariance[0][2] == pytest.approx(3)
    assert result.age_covariance[1][2] == pytest.approx(3 + variance + cross_covariance)
    assert result.age_covariance[2][2] == pytest.approx(
        3 + 2 * variance + 2 * cross_covariance
    )


def test_correlated_increments_make_diagonal_only_variance_wrong() -> None:
    result = positive_increment_moments(
        (F(0), F(0)), ((F(1), F(1, 2)), (F(1, 2), F(1)))
    )
    diagonal_only = (
        result.increment_covariance[0][0] + result.increment_covariance[1][1]
    )
    assert result.age_covariance[2][2] > diagonal_only


@pytest.mark.parametrize(
    "covariance", [((F(1), F(2)), (F(2), F(1))), ((F(0), F(1)), (F(1), F(1)))]
)
def test_invalid_covariance_is_refused(covariance: tuple[tuple[F, ...], ...]) -> None:
    with pytest.raises(ValueError, match="positive semidefinite"):
        positive_increment_moments((F(0), F(0)), covariance)


def test_inconsistent_shapes_and_asymmetry_are_refused() -> None:
    with pytest.raises(ValueError):
        positive_increment_moments((F(0),), ((F(1), F(0)),))
    with pytest.raises(ValueError, match="symmetric"):
        positive_increment_moments((F(0), F(0)), ((F(1), F(0)), (F(1), F(1))))


def test_unrepresentable_moments_are_refused() -> None:
    with pytest.raises(ValueError, match="floating-point range"):
        positive_increment_moments((F(-1000),), ((F(1),),))
    with pytest.raises(ValueError, match="floating-point range"):
        positive_increment_moments((F(1000),), ((F(1),),))
