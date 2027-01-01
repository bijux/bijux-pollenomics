"""Fixed-rule risk over finite, explicitly supplied count laws."""

from __future__ import annotations

from fractions import Fraction

from .experiments import Matrix, probability_rows


def total_variation(
    left: tuple[Fraction, ...], right: tuple[Fraction, ...]
) -> Fraction:
    """Exact total variation for distributions on a common finite outcome axis."""
    probability_rows((left, right))
    return sum((abs(a - b) for a, b in zip(left, right, strict=True)), Fraction()) / 2


def fixed_rule_risk(
    distribution: tuple[Fraction, ...], losses: tuple[Fraction, ...]
) -> Fraction:
    """Frequentist risk under a fixed truth and fixed observation-to-loss rule."""
    probability_rows((distribution,))
    if len(distribution) != len(losses) or any(
        not isinstance(v, Fraction) or v < 0 for v in losses
    ):
        raise ValueError("A finite nonnegative loss is required for each outcome")
    return sum(
        (p * loss for p, loss in zip(distribution, losses, strict=True)), Fraction()
    )


def finite_neighborhood_risk(
    fitted: tuple[Fraction, ...],
    alternatives: Matrix,
    losses: tuple[Fraction, ...],
    radius: Fraction,
) -> tuple[Fraction, tuple[int, ...]]:
    """Enumerate all supplied laws inside an exact data-law TV neighborhood."""
    if not isinstance(radius, Fraction) or not 0 <= radius <= 1:
        raise ValueError("Total variation radius must be an exact fraction in [0, 1]")
    probability_rows((fitted, *alternatives))
    fixed_rule_risk(fitted, losses)
    candidates = [
        (i, fixed_rule_risk(row, losses))
        for i, row in enumerate(alternatives)
        if total_variation(fitted, row) <= radius
    ]
    if not candidates:
        raise ValueError("No supplied alternative is within the declared neighborhood")
    maximum = max(value for _, value in candidates)
    return maximum, tuple(i for i, value in candidates if value == maximum)
