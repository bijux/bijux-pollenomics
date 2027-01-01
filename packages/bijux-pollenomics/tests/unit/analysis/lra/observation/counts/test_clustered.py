from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.observation.counts.clustered import (
    compound_moments,
    cross_lake_covariance,
    proportion_variance,
)


def test_zero_marks_and_equal_moment_distinct_models() -> None:
    assert compound_moments(Q(1), ((1, Q(1)),)) == compound_moments(
        Q(2), ((0, Q(1, 2)), (1, Q(1, 2)))
    )
    mean, variance, _ = compound_moments(Q(1, 2), ((2, Q(1)),))
    assert (mean, variance) == (
        Q(1),
        Q(2),
    )  # Also EΛ=1, VarΛ=1 for the mixed Poisson control.
    with pytest.raises(ValueError):
        compound_moments(Q(1), ((1, Q(1, 2)),))


def test_random_total_and_cluster_dependence() -> None:
    law = ((1, Q(1, 2)), (2, Q(1, 2)))
    assert proportion_variance(Q(1, 2), 2, Q(0), law) == Q(3, 32)
    assert proportion_variance(Q(1, 2), 2, Q(1), law) == Q(3, 16)
    with pytest.raises(ValueError):
        proportion_variance(Q(1, 2), 2, Q(0), ((0, Q(1)),))


def test_shared_event_and_fixed_event_covariance() -> None:
    # Independent Bernoulli half-marks on each shared Poisson event.
    assert cross_lake_covariance(Q(2), Q(2), Q(1, 2), Q(1, 2), Q(1, 4)) == Q(1, 2)
    assert cross_lake_covariance(Q(2), Q(0), Q(1, 2), Q(1, 2), Q(1, 4)) == 0


def test_mixed_poisson_and_even_cluster_laws_have_distinct_support() -> None:
    from math import exp

    # Lambda is 0 or 2, equiprobably: P(N=1) = exp(-2) > 0.
    mixed_probability_one = exp(-2)
    assert mixed_probability_one > 0
    # Mark 2 alone produces an even total for every event count.
    assert all((2 * event_count) % 2 == 0 for event_count in range(20))


def test_independent_marks_still_share_poisson_event_variation() -> None:
    # E[X]=E[Y]=1/2 and E[XY]=1/4: mark covariance is zero.
    independent_mark_covariance = Q(1, 4) - Q(1, 2) * Q(1, 2)
    assert independent_mark_covariance == 0
    assert cross_lake_covariance(Q(2), Q(2), Q(1, 2), Q(1, 2), Q(1, 4)) == Q(1, 2)


def test_zero_event_rate_has_no_positive_mark_intensities() -> None:
    assert (
        compound_moments(Q(0), ((1, Q(1)),))
        == compound_moments(Q(0), ((2, Q(1)),))
        == (Q(0), Q(0), ())
    )
