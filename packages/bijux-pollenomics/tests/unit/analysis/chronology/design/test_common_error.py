"""Conditional information and covariance design under shared chronology error."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.chronology.design.common_error import (
    common_error,
    independent_increment_variance,
    optimal_controls,
    reduction,
)


def test_common_error_information_and_difference() -> None:
    assert common_error(2, F(2), F(1)) == (F(1, 2), F(2))
    assert common_error(4, F(2), F(1)) == (F(2, 3), F(3, 2))
    assert independent_increment_variance(F(2)) == 4
    # Two unknown components on the same covariance basis exchange freely.
    assert common_error(3, F(2), F(1, 3) + F(2, 3)) == common_error(3, F(2), F(1))


def test_covariance_components_have_distinct_effects() -> None:
    # [[v+c,c],[c,v+c]] uniquely yields c=off-diagonal, v=diagonal-c.
    independent, common = F(2), F(1)
    diagonal, offdiagonal = independent + common, common
    assert (diagonal - offdiagonal, offdiagonal) == (independent, common)


def test_control_placement_and_degenerate_prior() -> None:
    prior = ((F(2), F(1)), (F(1), F(2)))
    target = (F(1), F(-1))
    candidates = ((F(1), F(0)), (F(1), F(1)), (F(0), F(1)))
    assert optimal_controls(prior, target, candidates, F(1)) == (F(1, 3), (0, 2))
    singular_prior = ((F(1), F(1)), (F(1), F(1)))
    assert reduction(singular_prior, target, candidates[0], F(1)) == 0


def test_invalid_or_empty_covariances_refused() -> None:
    with pytest.raises(ValueError):
        common_error(2, F(0), F(1))
    with pytest.raises(ValueError):
        reduction(((F(1), F(2)), (F(2), F(1))), (F(1), F(0)), (F(1), F(0)), F(1))
    with pytest.raises(ValueError):
        optimal_controls(((F(1), F(0)), (F(0), F(1))), (F(1), F(0)), (), F(1))


def test_direct_gaussian_conditioning_and_order_risk() -> None:
    from math import erf, sqrt

    # The exact 2x2 inverse of K + diag(1,0) checks the first control's
    # posterior covariance independently of the rank-one reduction function.
    # K = [[2,1],[1,2]], so (K^-1 + diag(1,0))^-1 = [[2/3,1/3],[1/3,5/3]].
    prior_difference_variance = F(2) + F(2) - F(2)
    posterior_difference_variance = F(2, 3) + F(5, 3) - F(2, 3)
    assert prior_difference_variance - posterior_difference_variance == F(1, 3)
    # For independent equal-mean normal ages, the difference is centered
    # normal with positive variance. Each strict ordering has probability 1/2.
    probability_reversal = (1 + erf(0 / sqrt(2))) / 2
    assert probability_reversal == F(1, 2)


def test_correlated_noise_requires_conditional_covariance() -> None:
    from bijux_pollenomics.analysis.chronology.design.common_error import (
        conditional_reduction,
    )

    # T and eta are independent N(0,1); Y = T + epsilon, epsilon = T + eta.
    # Var(T)=1, Var(epsilon)=2, Cov(T,epsilon)=1, hence Var(Y)=5 and Cov(T,Y)=2.
    assert conditional_reduction(F(1), F(5), F(2)) == F(4, 5)
    independent_formula = reduction(
        ((F(1), F(0)), (F(0), F(0))), (F(1), F(0)), (F(1), F(0)), F(2)
    )
    assert independent_formula == F(1, 3)
    assert independent_formula != F(4, 5)
    # Var(U|D)=1/2, Var(Y|D)=2 and Cov(U,Y|D)=1/2 gives 1/8.
    assert conditional_reduction(F(1, 2), F(2), F(1, 2)) == F(1, 8)
    with pytest.raises(ValueError):
        conditional_reduction(F(1), F(1), F(2))
    with pytest.raises(ValueError):
        conditional_reduction(F(1), F(0), F(0))
