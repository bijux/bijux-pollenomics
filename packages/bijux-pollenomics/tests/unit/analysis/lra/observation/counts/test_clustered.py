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
