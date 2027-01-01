"""Exact reference-productivity conversion and cycle controls."""

from fractions import Fraction
from math import prod


def convert_via_shared(a: Fraction, b: Fraction, c: Fraction) -> Fraction:
    """Compose A/B and B/C while retaining the same shared B."""
    if any(not isinstance(x, Fraction) or x <= 0 for x in (a, b, c)):
        raise ValueError("productivities must be positive exact fractions")
    return (a / b) * (b / c)


def cycle_consistent(ratios: tuple[Fraction, ...], tolerance: Fraction) -> bool:
    """Check whether a declared closed oriented cycle is within tolerance of one."""
    if (
        len(ratios) < 2
        or any(not isinstance(x, Fraction) or x <= 0 for x in ratios)
        or not isinstance(tolerance, Fraction)
        or tolerance < 0
    ):
        raise ValueError("cycle needs positive exact ratios and nonnegative tolerance")
    return abs(prod(ratios, start=Fraction(1)) - 1) <= tolerance
