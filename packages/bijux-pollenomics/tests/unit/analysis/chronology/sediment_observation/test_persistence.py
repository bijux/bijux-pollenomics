from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.chronology.sediment_observation.persistence import (
    autocovariance,
    interior_jacobian_determinant,
    step_response,
)


def test_same_two_time_law_differs_at_lag_two() -> None:
    ar = tuple(autocovariance(h, Q(1, 2), Q(2), (Q(1),)) for h in range(3))
    filtered_white = tuple(
        autocovariance(h, Q(0), Q(1), (Q(1), Q(1))) for h in range(3)
    )
    assert ar == (Q(2), Q(1), Q(1, 2))
    assert filtered_white == (Q(2), Q(1), Q(0))
    assert autocovariance(1, Q(0), Q(2), (Q(1),)) == 0


def test_one_sample_ambiguity_and_two_sample_rank() -> None:
    assert step_response(Q(1), Q(0), Q(2)) == Q(1, 2)
    assert step_response(Q(1), Q(1, 2), Q(1)) == Q(1, 2)
    assert step_response(Q(1, 2), Q(0), Q(2)) == Q(1, 4)
    assert step_response(Q(3, 2), Q(0), Q(2)) == Q(3, 4)
    assert interior_jacobian_determinant(Q(1, 2), Q(3, 2), Q(0), Q(2)) == Q(1, 8)
    with pytest.raises(ValueError):
        interior_jacobian_determinant(Q(0), Q(1), Q(0), Q(2))
    with pytest.raises(ValueError):
        step_response(Q(1), Q(0), Q(0))


def test_delayed_stationary_filter_has_identical_full_covariance_law() -> None:
    for lag in range(10):
        assert autocovariance(lag, Q(1, 2), Q(2), (Q(1), Q(0))) == autocovariance(
            lag, Q(1, 2), Q(2), (Q(0), Q(1))
        )
