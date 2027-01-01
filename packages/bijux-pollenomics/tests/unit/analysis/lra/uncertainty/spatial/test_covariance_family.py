from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.uncertainty.spatial.covariance_family import (
    fitted_mse,
    national_variance,
)


def test_covariance_extrema_and_singular_controls() -> None:
    assert [national_variance(Q(r)) for r in (-1, 0, 1)] == [Q(0), Q(1, 2), Q(1)]
    with pytest.raises(ValueError):
        national_variance(Q(2))


def test_fitted_posterior_and_true_mse_are_distinct() -> None:
    assert fitted_mse(Q(0), Q(1)) == Q(3, 8)
    assert fitted_mse(Q(1), Q(1)) == Q(5, 8)
    assert fitted_mse(Q(0), Q(3)) == Q(1, 2)
    with pytest.raises(ValueError):
        fitted_mse(Q(0), Q(-1))
