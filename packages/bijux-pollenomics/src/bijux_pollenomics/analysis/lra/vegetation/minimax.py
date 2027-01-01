"""Exact minimax control for a bounded synthetic transport family."""

from fractions import Fraction


def minimax(interval: tuple[Fraction, Fraction]) -> tuple[Fraction, Fraction]:
    """Return the exact minimizer and worst squared loss on a closed interval."""
    if (
        not isinstance(interval, tuple)
        or len(interval) != 2
        or any(type(x) is not Fraction for x in interval)
        or not 0 <= interval[0] <= interval[1] <= 1
    ):
        raise ValueError("a nonempty closed exact interval within [0,1] is required")
    low, high = interval
    return (low + high) / 2, (high - low) ** 2 / 4


def loss(cover: Fraction, kernel: Fraction) -> Fraction:
    """Evaluate synthetic squared loss on its declared unit domain."""
    if any(type(x) is not Fraction or not 0 <= x <= 1 for x in (cover, kernel)):
        raise ValueError("cover and kernel must be exact values in [0,1]")
    return (cover - kernel) ** 2
