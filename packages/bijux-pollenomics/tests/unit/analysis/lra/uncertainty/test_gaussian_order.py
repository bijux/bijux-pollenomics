"""Independent synthetic controls for shared chronology uncertainty."""

from fractions import Fraction as F

import pytest
from scipy.special import ndtr

from bijux_pollenomics.analysis.lra.uncertainty.gaussian_order import (
    greater_date_probability,
)


def _prob(first_variance: int, second_variance: int, covariance: int):
    return greater_date_probability(
        first_mean=F(1),
        second_mean=F(0),
        first_variance=F(first_variance),
        second_variance=F(second_variance),
        covariance=F(covariance),
    )


def test_independent_common_error_and_negative_correlation() -> None:
    independent = _prob(1, 1, 0)
    common = _prob(2, 1, 1)
    negative = _prob(1, 1, -1)
    assert independent.difference_variance == 2
    assert common.difference_variance == 1
    assert negative.difference_variance == 4
    assert independent.probability == pytest.approx(float(ndtr(2**-0.5)), abs=1e-15)
    assert common.probability == pytest.approx(float(ndtr(1)), abs=1e-15)
    assert negative.probability == pytest.approx(float(ndtr(0.5)), abs=1e-15)


def test_degenerate_strict_equality_and_invalid_covariance() -> None:
    def fixed(first: int, second: int):
        return greater_date_probability(
            first_mean=F(first),
            second_mean=F(second),
            first_variance=F(1),
            second_variance=F(1),
            covariance=F(1),
        )

    assert fixed(1, 0).probability == 1.0
    assert fixed(0, 1).probability == 0.0
    assert fixed(0, 0).probability == 0.0
    assert fixed(0, 0).method == "deterministic"
    with pytest.raises(ValueError, match="positive semidefinite"):
        _prob(1, 1, 2)
    with pytest.raises(ValueError, match="positive semidefinite"):
        _prob(-1, 1, 0)


def test_same_first_two_moments_need_not_give_same_order_probability() -> None:
    # A joint mixture has (T1,T2)=(-1,0) with probability 3/4 and
    # (3,0) with probability 1/4: mean=(0,0), covariance diag(3,0).
    mixture = ((F(-1), F(0), F(3, 4)), (F(3), F(0), F(1, 4)))
    mean = sum((first * weight for first, _, weight in mixture), F(0))
    variance = sum(((first - mean) ** 2 * weight for first, _, weight in mixture), F(0))
    order = sum((weight for first, second, weight in mixture if first > second), F(0))
    gaussian = greater_date_probability(
        first_mean=mean,
        second_mean=F(0),
        first_variance=variance,
        second_variance=F(0),
        covariance=F(0),
    )
    assert mean == 0 and variance == 3 and order == F(1, 4)
    assert gaussian.probability == 0.5


def test_extreme_float_saturation_and_underflow_refuse_false_certainty() -> None:
    with pytest.raises(ValueError, match="float range"):
        greater_date_probability(
            first_mean=F(100),
            second_mean=F(0),
            first_variance=F(1),
            second_variance=F(0),
            covariance=F(0),
        )
    with pytest.raises(ValueError, match="float range"):
        greater_date_probability(
            first_mean=F(1, 10**400),
            second_mean=F(0),
            first_variance=F(1),
            second_variance=F(0),
            covariance=F(0),
        )


def test_nonzero_difference_rounded_to_half_is_not_reported_as_tie() -> None:
    with pytest.raises(ValueError, match="float range"):
        greater_date_probability(
            first_mean=F(1, 10**100),
            second_mean=F(0),
            first_variance=F(1),
            second_variance=F(0),
            covariance=F(0),
        )
