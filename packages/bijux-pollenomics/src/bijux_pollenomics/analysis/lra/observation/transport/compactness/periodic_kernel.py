"""Exact spectrum of a synthetic periodic Poisson transport kernel."""

from fractions import Fraction


def mode_gain(frequency: int) -> Fraction:
    """Return the Fourier gain for an integer frequency."""
    if type(frequency) is not int or abs(frequency) > 10_000:
        raise ValueError("frequency must be a bounded integer")
    return Fraction(1, 2 ** abs(frequency))


def truncated_hilbert_schmidt_squared(max_frequency: int) -> Fraction:
    """Return the squared Hilbert–Schmidt norm of modes |n|≤N."""
    if type(max_frequency) is not int or not 0 <= max_frequency <= 10_000:
        raise ValueError("maximum frequency must be a bounded nonnegative integer")
    return 1 + 2 * sum(
        (mode_gain(n) ** 2 for n in range(1, max_frequency + 1)), Fraction(0)
    )
