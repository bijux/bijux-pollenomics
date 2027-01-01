"""Exact finite Bayesian control for a shared discrepancy parameter."""

from fractions import Fraction
from typing import NamedTuple


class State(NamedTuple):
    """A binary target and one discrepancy shared across all observations."""

    target: int
    discrepancy: int


def posterior(
    prior: dict[State, Fraction], successes: int, total: int
) -> dict[State, Fraction]:
    """Update exact state probabilities for IID Bernoulli observations.

    Conditional on state (t, d), the success probability is (1+t+d)/4.
    The discrepancy is sampled once, not independently for each observation.
    Prior-zero states remain absent. This is a synthetic observation model.
    """
    if (
        not prior
        or type(successes) is not int
        or type(total) is not int
        or not 0 <= successes <= total
        or any(
            not isinstance(s, State)
            or type(s.target) is not int
            or type(s.discrepancy) is not int
            or s.target not in (0, 1)
            or s.discrepancy not in (0, 1)
            or not isinstance(w, Fraction)
            or w < 0
            for s, w in prior.items()
        )
        or sum(prior.values(), Fraction()) != 1
    ):
        raise ValueError(
            "a probability prior on binary states and valid counts are required"
        )
    mass = {}
    for state, weight in prior.items():
        p = Fraction(1 + state.target + state.discrepancy, 4)
        mass[state] = weight * p**successes * (1 - p) ** (total - successes)
    normalizer = sum(mass.values(), Fraction())
    if normalizer == 0:
        raise ValueError("observation has zero prior-predictive probability")
    return {state: weight / normalizer for state, weight in mass.items()}
