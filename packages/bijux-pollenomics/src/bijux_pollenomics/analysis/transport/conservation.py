"""Exact storage and boundary-flux control for a declared synthetic PDE."""

from fractions import Fraction


def affine_balance(
    time: Fraction,
) -> tuple[Fraction, Fraction, Fraction, Fraction, Fraction, Fraction]:
    """Mass, mass rate, outward left/right flux, deposition and source on (0,1)."""
    if type(time) is not Fraction or time < 0:
        raise ValueError("time must be a nonnegative rational")
    return (
        Fraction(3, 2) + time,
        Fraction(1),
        Fraction(1),
        Fraction(-1),
        Fraction(3, 2) + time,
        Fraction(5, 2) + time,
    )
