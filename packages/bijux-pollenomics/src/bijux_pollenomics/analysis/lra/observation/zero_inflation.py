"""Exact binary detection projection of a zero-inflated Poisson model."""

from __future__ import annotations

from fractions import Fraction
from math import comb


def zero_probability(structural: Fraction, poisson_zero: Fraction) -> Fraction:
    """P(X=0) for structural probability π and supplied exp(-λ)."""
    if not isinstance(structural, Fraction) or not 0 <= structural <= 1:
        raise ValueError("Structural probability must be an exact fraction in [0, 1]")
    if not isinstance(poisson_zero, Fraction) or not 0 < poisson_zero < 1:
        raise ValueError("A strictly positive finite Poisson intensity is required")
    return structural + (1 - structural) * poisson_zero


def replicate_detection_law(zero: Fraction, replicates: int) -> tuple[Fraction, ...]:
    """Distribution of positive-count replicates under independent repetition."""
    if not isinstance(zero, Fraction) or not 0 <= zero <= 1:
        raise ValueError("Zero probability must be an exact fraction in [0, 1]")
    if (
        not isinstance(replicates, int)
        or isinstance(replicates, bool)
        or not 0 <= replicates <= 100
    ):
        raise ValueError("An integer replicate count in [0, 100] is required")
    return tuple(
        Fraction(comb(replicates, k)) * (1 - zero) ** k * zero ** (replicates - k)
        for k in range(replicates + 1)
    )
