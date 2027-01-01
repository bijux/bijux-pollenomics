"""Exact controls for one shared-discrepancy Bayesian model."""

from fractions import Fraction as F
from itertools import product

import pytest

from bijux_pollenomics.analysis.lra.inverse_certificates.discrepancy_posterior import (
    State,
    posterior,
)


def test_complete_finite_data_laws_and_balanced_posterior() -> None:
    prior = {State(t, d): F(1, 4) for t in (0, 1) for d in (0, 1)}
    for total in range(1, 7):
        for observations in product((0, 1), repeat=total):
            s = sum(observations)
            result = posterior(prior, s, total)
            assert result[State(0, 1)] == result[State(1, 0)]
    result = posterior(prior, 3, 6)
    assert result[State(0, 0)] / result[State(0, 1)] == F(3, 4) ** 3
    assert result[State(1, 1)] == result[State(0, 0)]


def test_prior_restriction_identifies_and_prior_odds_remain() -> None:
    restricted = {State(0, 0): F(1, 2), State(1, 0): F(1, 2)}
    assert posterior(restricted, 4, 4)[State(1, 0)] == F(16, 17)
    asymmetric = {State(0, 1): F(1, 3), State(1, 0): F(2, 3)}
    assert posterior(asymmetric, 100, 200) == asymmetric


def test_invalid_prior_and_counts_refuse() -> None:
    with pytest.raises(ValueError):
        posterior({State(0, 0): F(2)}, 0, 1)
    with pytest.raises(ValueError):
        posterior({State(0, 0): F(1)}, 2, 1)
    with pytest.raises(ValueError):
        posterior({State(0, 2): F(1)}, 0, 1)
