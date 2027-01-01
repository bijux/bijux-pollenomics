"""A binary logistic-normal observation design with shared biological states."""

from fractions import Fraction
import math


def shared_pair_law(q: Fraction) -> tuple[Fraction, Fraction, Fraction, Fraction]:
    """Return ordered two-trial probabilities for the attainable pair moment q.

    The entries correspond to (00, 01, 10, 11).  The symmetric binary
    logistic-normal model attains exactly 1/4 <= q < 1/2 for finite variance.
    """
    if not isinstance(q, Fraction) or not Fraction(1, 4) <= q < Fraction(1, 2):
        raise ValueError("pair moment must be an exact fraction in [1/4, 1/2)")
    return q, Fraction(1, 2) - q, Fraction(1, 2) - q, q


def count_law(q: Fraction) -> tuple[Fraction, Fraction, Fraction]:
    """Return probabilities for zero, one and two successes in a shared pair."""
    p00, p01, p10, p11 = shared_pair_law(q)
    return p00, p01 + p10, p11


def numerical_pair_moment(standard_deviation: float) -> float:
    """Approximate E[logistic(Z)**2]; this is a diagnostic, not an enclosure."""
    if not isinstance(standard_deviation, float) or not math.isfinite(
        standard_deviation
    ):
        raise ValueError("standard deviation must be a finite nonnegative float")
    if standard_deviation < 0:
        raise ValueError("standard deviation must be a finite nonnegative float")
    intervals = 1024
    step = 8.0 / intervals

    def integrand(x: float) -> float:
        return (
            math.exp(-(x * x) / 2)
            / math.sqrt(2 * math.pi)
            * math.tanh(standard_deviation * x / 2) ** 2
        )

    total = integrand(0.0) + integrand(8.0)
    total += 4 * sum(integrand(step * i) for i in range(1, intervals, 2))
    total += 2 * sum(integrand(step * i) for i in range(2, intervals, 2))
    return 0.25 + 0.5 * step * total / 3
