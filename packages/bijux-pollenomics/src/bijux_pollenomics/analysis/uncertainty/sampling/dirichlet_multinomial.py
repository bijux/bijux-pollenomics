"""Exact finite Dirichlet-multinomial probabilities and moment certificates."""

from fractions import Fraction
from math import factorial


def _parameters(alpha: tuple[Fraction, ...], n: int) -> Fraction:
    if (
        not isinstance(alpha, tuple)
        or len(alpha) < 2
        or any(type(a) is not Fraction or a <= 0 for a in alpha)
        or type(n) is not int
        or n < 0
    ):
        raise ValueError(
            "at least two strictly positive rational shapes and n >= 0 required"
        )
    return sum(alpha, Fraction())


def covariance(alpha: tuple[Fraction, ...], n: int) -> tuple[tuple[Fraction, ...], ...]:
    """Conditional count covariance for a single multinomial count given P ~ Dir(alpha)."""
    total = _parameters(alpha, n)
    p = tuple(a / total for a in alpha)
    factor = n * (n + total) / (1 + total)
    return tuple(
        tuple(
            factor * (p[i] * (1 if i == j else 0) - p[i] * p[j]) for j in range(len(p))
        )
        for i in range(len(p))
    )


def probability(alpha: tuple[Fraction, ...], counts: tuple[int, ...]) -> Fraction:
    """Exact integrated probability of an ordered finite count vector."""
    if not isinstance(counts, tuple) or any(
        type(x) is not int or x < 0 for x in counts
    ):
        raise ValueError("counts must be nonnegative integers")
    n = sum(counts)
    total = _parameters(alpha, n)
    if len(counts) != len(alpha):
        raise ValueError("count and taxon axes must match")
    result = Fraction(factorial(n))
    for a, count in zip(alpha, counts, strict=True):
        result /= factorial(count)
        for k in range(count):
            result *= a + k
    for k in range(n):
        result /= total + k
    return result
