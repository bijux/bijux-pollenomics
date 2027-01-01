"""Exact simplex fiber for an excluded taxon with a shared response."""

from fractions import Fraction


def endpoints(
    observed_first: Fraction,
) -> tuple[tuple[Fraction, Fraction, Fraction], tuple[Fraction, Fraction, Fraction]]:
    """Return the two endpoint witnesses for (c1+c3, c2)=(p,1-p)."""
    if type(observed_first) is not Fraction or not 0 <= observed_first <= 1:
        raise ValueError("an exact observed fraction in [0,1] is required")
    p = observed_first
    return (Fraction(0), 1 - p, p), (p, 1 - p, Fraction(0))
