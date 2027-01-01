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
    with pytest.raises(ValueError, match="numerical range"):
        positive_increment_moments((F(-1000),), ((F(1),),))
    with pytest.raises(ValueError, match="numerical range"):
        positive_increment_moments((F(1000),), ((F(1),),))
    with pytest.raises(ValueError, match="numerical range"):
        positive_increment_moments((F(0),), ((F(0),),), initial_age=F(10**16))
    with pytest.raises(ValueError, match="numerical range"):
        positive_increment_moments((F(0),), ((F(0),),), initial_variance=F(1, 10**400))


def test_tiny_singular_anticorrelation_retains_positive_variance() -> None:
    value = F(1, 10**16)
    result = positive_increment_moments(
        (F(0), F(0)), ((value, -value), (-value, value))
    )
    # For Z2 = -Z1, Var(exp(Z1) + exp(-Z1)) / (2 c²) tends to 1.
    assert result.age_covariance[2][2] == pytest.approx(2e-32, rel=1e-14)


def test_high_precision_anticorrelation_matches_independent_calculation() -> None:
    value = F(123456789, 10**57)
    result = positive_increment_moments(
        (F(0), F(0)), ((value, -value), (-value, value))
    )
    # Independently evaluated with 300-digit decimal precision from
    # 2 exp(c) [exp(c) + exp(-c) - 2].
    assert result.age_covariance[2][2] == pytest.approx(
        3.0483157500381042e-98, rel=1e-13
    )


def test_small_increment_variance_retains_significant_digits() -> None:
    value = F(123456789, 10**107)
    result = positive_increment_moments((F(0),), ((value,),))
    assert result.increment_covariance[0][0] == pytest.approx(1.23456789e-99, rel=1e-14)


def test_random_initial_age_may_be_correlated_with_log_increment() -> None:
    result = positive_increment_moments(
        (F(0),), ((F(1),),), initial_variance=F(1), initial_log_covariance=(F(1, 2),)
    )
    assert result.age_covariance[0][1] == pytest.approx(1 + sqrt(e) / 2)
    assert result.age_covariance[1][1] == pytest.approx(1 + sqrt(e) + e * (e - 1))
    with pytest.raises(ValueError, match="positive semidefinite"):
        positive_increment_moments(
            (F(0),), ((F(1),),), initial_variance=F(1), initial_log_covariance=(F(2),)
        )


def test_large_deterministic_increment_does_not_overflow_zero_covariance() -> None:
    result = positive_increment_moments((F(460),), ((F(0),),))
    assert result.increment_mean[0] > 1e199
    assert result.age_covariance[1][1] == 0
