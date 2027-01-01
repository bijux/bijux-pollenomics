"""Exact finite experiments, decisions and parameter-independent processing."""

from __future__ import annotations

from fractions import Fraction
from itertools import product
from typing import TypeAlias

Rational: TypeAlias = Fraction
Matrix: TypeAlias = tuple[tuple[Rational, ...], ...]

MAX_EXHAUSTIVE_RULES = 100_000


def probability_rows(rows: Matrix) -> Matrix:
    """Admit finite nonempty stochastic rows on a common observation axis."""
    if not rows or not rows[0] or any(len(row) != len(rows[0]) for row in rows):
        raise ValueError("A nonempty rectangular probability matrix is required")
    if any(not isinstance(p, Fraction) or p < 0 for row in rows for p in row):
        raise ValueError("Probabilities must be nonnegative exact fractions")
    if any(sum(row) != 1 for row in rows):
        raise ValueError("Each probability row must sum to one")
    return rows


def garble(experiment: Matrix, channel: Matrix) -> Matrix:
    """Apply one stochastic channel to every parameter row."""
    probability_rows(experiment)
    probability_rows(channel)
    if len(channel) != len(experiment[0]):
        raise ValueError("Channel input axis does not match experiment observations")
    return tuple(
        tuple(
            sum((row[j] * channel[j][k] for j in range(len(channel))), Fraction())
            for k in range(len(channel[0]))
        )
        for row in experiment
    )


def bayes_optimal_risk(
    experiment: Matrix, prior: tuple[Rational, ...], losses: Matrix
) -> Rational:
    """Minimize prior expected loss over all finite, possibly randomized rules.

    A deterministic minimum exists: randomization is a convex combination of
    actions and cannot lower the minimum at any observation.
    """
    probability_rows(experiment)
    if (
        len(prior) != len(experiment)
        or any(not isinstance(p, Fraction) or p < 0 for p in prior)
        or sum(prior) != 1
    ):
        raise ValueError("Prior must be an exact probability on parameter states")
    if (
        len(losses) != len(prior)
        or not losses
        or not losses[0]
        or any(len(row) != len(losses[0]) for row in losses)
    ):
        raise ValueError(
            "Loss matrix must have one row per state and a common action axis"
        )
    if any(not isinstance(x, Fraction) or x < 0 for row in losses for x in row):
        raise ValueError("Losses must be finite nonnegative fractions")
    return sum(
        (
            min(
                sum(
                    (
                        prior[i] * experiment[i][y] * losses[i][a]
                        for i in range(len(prior))
                    ),
                    Fraction(),
                )
                for a in range(len(losses[0]))
            )
            for y in range(len(experiment[0]))
        ),
        Fraction(),
    )


def exhaustive_rule_risks(
    experiment: Matrix, prior: tuple[Rational, ...], losses: Matrix
) -> tuple[Rational, ...]:
    """Enumerate deterministic risks for independent finite-certificate checks."""
    bayes_optimal_risk(experiment, prior, losses)
    rule_count = 1
    for _ in experiment[0]:
        if rule_count > MAX_EXHAUSTIVE_RULES // len(losses[0]):
            raise ValueError(
                "Finite decision-rule enumeration exceeds the supported bound"
            )
        rule_count *= len(losses[0])
    return tuple(
        sum(
            (
                prior[i] * experiment[i][y] * losses[i][rule[y]]
                for i in range(len(prior))
                for y in range(len(experiment[0]))
            ),
            Fraction(),
        )
        for rule in product(range(len(losses[0])), repeat=len(experiment[0]))
    )
