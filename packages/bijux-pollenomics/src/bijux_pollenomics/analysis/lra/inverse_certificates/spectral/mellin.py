"""Synthetic log-scale Mellin multiplier and exact spectral-support controls."""

from fractions import Fraction
from math import cos, exp, isfinite, sin


def exponential_multiplier(frequency: Fraction) -> Fraction:
    """Fourier integral of exp(-|t|), evaluated at an exact real frequency."""
    if type(frequency) is not Fraction:
        raise ValueError("an exact finite rational frequency is required")
    return 2 / (1 + frequency * frequency)


def truncated_exponential_transform(
    frequency: float, radius: float
) -> tuple[float, float]:
    """Numerical finite transform and mathematical tail bound; no rounding enclosure."""
    if not isfinite(frequency) or not isfinite(radius) or radius < 0:
        raise ValueError("a finite frequency and nonnegative cutoff are required")
    result = (
        2
        * (
            1
            - exp(-radius)
            * (cos(frequency * radius) - frequency * sin(frequency * radius))
        )
        / (1 + frequency * frequency)
    )
    return result, 2 * exp(-radius)


def overlaps(left: tuple[Fraction, Fraction], right: tuple[Fraction, Fraction]) -> bool:
    """Whether two positive-width spectral intervals overlap in positive measure."""
    if (
        any(type(x) is not Fraction for x in (*left, *right))
        or left[0] >= left[1]
        or right[0] >= right[1]
    ):
        raise ValueError("spectral intervals must have exact ordered endpoints")
    return max(left[0], right[0]) < min(left[1], right[1])
