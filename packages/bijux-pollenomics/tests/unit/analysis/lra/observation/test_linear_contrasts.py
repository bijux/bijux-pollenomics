"""Verify constraint feasibility, covariance and exact optimality."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.observation.linear_contrasts import (
    minimum_variance_weights,
)


def test_exact_optimum_and_redundant_constraint() -> None:
    sigma = ((F(1), F(0)), (F(0), F(1)))
    c = ((F(1), F(1)), (F(2), F(2)), (F(1), F(-1)))
    weights, variance = minimum_variance_weights(sigma, c, (F(1), F(2), F(0)))
    assert weights == (F(1, 2), F(1, 2))
    assert variance == F(1, 2)
    assert all(
        sum(a * b for a, b in zip(row, weights, strict=True)) == target
        for row, target in zip(c, (F(1), F(2), F(0)), strict=True)
    )


def test_confounded_target_and_singular_covariance_are_refused() -> None:
    sigma = ((F(1), F(0)), (F(0), F(1)))
    with pytest.raises(ValueError, match="infeasible"):
        minimum_variance_weights(sigma, ((F(1), F(1)), (F(1), F(1))), (F(1), F(0)))
    with pytest.raises(ValueError, match="positive definite"):
        minimum_variance_weights(((F(1), F(1)), (F(1), F(1))), ((F(1), F(0)),), (F(1),))
