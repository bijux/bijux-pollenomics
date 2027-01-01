"""Enumerate posterior predictive tails and their finite null law."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.observation.posterior_predictive import (
    posterior_predictive_tail,
)


def test_reused_observation_gives_nonuniform_exact_null_distribution() -> None:
    likelihood = ((F(3, 4), F(1, 4)), (F(1, 4), F(3, 4)))
    discrepancy = ((F(0), F(1)), (F(0), F(1)))
    prior = (F(1, 2), F(1, 2))
    values = tuple(
        posterior_predictive_tail(likelihood, prior, discrepancy, y) for y in (0, 1)
    )
    assert values == (F(1), F(5, 8))
    # Under the symmetric prior predictive null, each output has probability 1/2.
    assert sum(prior[i] * likelihood[i][1] for i in range(2)) == F(1, 2)
    # A randomized independent fair null test at level 1/2 rejects with probability 1/2.
    fair_null = (F(1, 2), F(1, 2))
    reject = (F(0), F(1))
    assert sum(
        p * decision for p, decision in zip(fair_null, reject, strict=True)
    ) == F(1, 2)


def test_point_prior_and_zero_predictive_outcome() -> None:
    discrepancy = ((F(0), F(1)), (F(0), F(1)))
    likelihood = ((F(1, 2), F(1, 2)), (F(0), F(1)))
    assert posterior_predictive_tail(likelihood, (F(1), F(0)), discrepancy, 1) == F(
        1, 2
    )
    with pytest.raises(ValueError, match="zero prior predictive"):
        posterior_predictive_tail(likelihood, (F(0), F(1)), discrepancy, 0)
