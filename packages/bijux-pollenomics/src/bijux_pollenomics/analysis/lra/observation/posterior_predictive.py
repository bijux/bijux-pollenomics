"""Exact posterior predictive tails for a declared finite Bayesian model."""

from __future__ import annotations

from fractions import Fraction

from .experiments import Matrix, probability_rows


def posterior_predictive_tail(
    likelihood: Matrix,
    prior: tuple[Fraction, ...],
    discrepancies: Matrix,
    observed: int,
) -> Fraction:
    """Compute inclusive P(T(Xrep, θ) >= T(x, θ) | x)."""
    probability_rows(likelihood)
    if (
        len(prior) != len(likelihood)
        or any(not isinstance(p, Fraction) or p < 0 for p in prior)
        or sum(prior) != 1
    ):
        raise ValueError("An exact proper prior is required")
    if len(discrepancies) != len(likelihood) or any(
        len(row) != len(likelihood[0]) for row in discrepancies
    ):
        raise ValueError("Discrepancies must share the state and outcome axes")
    if any(not isinstance(v, Fraction) for row in discrepancies for v in row):
        raise ValueError("Discrepancies must be exact fractions")
    if (
        not isinstance(observed, int)
        or isinstance(observed, bool)
        or not 0 <= observed < len(likelihood[0])
    ):
        raise ValueError("Observed outcome is not on the declared axis")
    denominator = sum(
        (prior[i] * likelihood[i][observed] for i in range(len(prior))), Fraction()
    )
    if denominator == 0:
        raise ValueError("Observed outcome has zero prior predictive probability")
    return sum(
        (
            prior[i] * likelihood[i][observed] * likelihood[i][y] / denominator
            for i in range(len(prior))
            for y in range(len(likelihood[0]))
            if discrepancies[i][y] >= discrepancies[i][observed]
        ),
        Fraction(),
    )
