"""Exact-rational reference for supplied regional count and response inputs."""

from __future__ import annotations

from collections.abc import Sequence
from fractions import Fraction
from math import isfinite


def exact_cover(
    counts: Sequence[float], ppe: Sequence[float], deposition: Sequence[float]
) -> tuple[Fraction, ...]:
    """Normalize represented nonnegative counts by positive represented responses.

    This derives the same REVEALS ratio independently with rational arithmetic;
    it is conditional on the supplied factors and does not verify their physics.
    """
    if not counts or len(counts) != len(ppe) or len(counts) != len(deposition):
        raise ValueError("matched nonempty axes required")
    if any(
        isinstance(x, bool) or x < 0 or x > 2**53 or not isfinite(x) or int(x) != x
        for x in counts
    ):
        raise ValueError("exactly represented nonnegative integer counts required")
    if any(
        isinstance(x, bool) or not isfinite(x) or x <= 0 for x in (*ppe, *deposition)
    ):
        raise ValueError("finite positive responses required")
    weights = [
        Fraction.from_float(float(c))
        / Fraction.from_float(float(p))
        / Fraction.from_float(float(k))
        for c, p, k in zip(counts, ppe, deposition, strict=True)
    ]
    total = sum(weights, Fraction())
    if total <= 0:
        raise ValueError("positive count support required")
    return tuple(100 * weight / total for weight in weights)


def ratio_sensitivity_bounds(
    reference: Sequence[Fraction], relative_weight_change: Fraction
) -> tuple[tuple[Fraction, Fraction], ...]:
    """Bound each share when positive weights vary within a declared relative box.

    The interval is a deterministic counterfactual, not a probability statement;
    marginal extrema need not be jointly attained by all components.
    """
    if (
        not reference
        or any(value < 0 for value in reference)
        or sum(reference, Fraction()) != 100
        or not 0 <= relative_weight_change < 1
    ):
        raise ValueError("closed reference and relative weight box required")
    low, high = 1 - relative_weight_change, 1 + relative_weight_change
    bounds = []
    for value in reference:
        other = 100 - value
        minimum = 100 * low * value / (low * value + high * other)
        maximum = 100 * high * value / (high * value + low * other)
        bounds.append((minimum, maximum))
    return tuple(bounds)


def log_weight_conditioning(reference: Sequence[Fraction]) -> tuple[Fraction, ...]:
    """Return each closed share's absolute log-weight Jacobian row sum.

    Holding structural zero weights fixed, for fractions p the derivative
    with respect to an active positive log weight j is
    p_i (1[j=i] - p_j). Its absolute row sum is 2 p_i (1-p_i).
    This is a local deterministic sensitivity, not model uncertainty.
    """
    if (
        not reference
        or any(value < 0 for value in reference)
        or sum(reference, Fraction()) != 100
    ):
        raise ValueError("closed nonnegative reference required")
    return tuple(2 * (value / 100) * (1 - value / 100) for value in reference)
