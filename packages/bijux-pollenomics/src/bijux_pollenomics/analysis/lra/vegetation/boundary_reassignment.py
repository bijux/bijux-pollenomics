"""Exact composition displacement under one-sided count reassignment."""

from fractions import Fraction


def reassignment(
    retained: tuple[int, ...], added: tuple[int, ...]
) -> tuple[Fraction, Fraction]:
    """Return total variation and its sharp C/(B+C) upper bound."""
    if (
        not retained
        or len(retained) != len(added)
        or any(type(x) is not int or x < 0 for x in (*retained, *added))
    ):
        raise ValueError("aligned nonnegative integer taxon counts are required")
    b, c = sum(retained), sum(added)
    if b == 0:
        raise ValueError("the retained window must have positive count support")
    tv = (
        sum(
            (
                abs(Fraction(u, b) - Fraction(u + v, b + c))
                for u, v in zip(retained, added, strict=True)
            ),
            Fraction(),
        )
        / 2
    )
    return tv, Fraction(c, b + c)
