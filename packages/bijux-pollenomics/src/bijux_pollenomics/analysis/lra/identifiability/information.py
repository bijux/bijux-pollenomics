"""Exact finite-dimensional efficient-information controls."""

from fractions import Fraction


def efficient_information(
    target: Fraction, cross: Fraction, nuisance: Fraction
) -> Fraction:
    """Project one target score away from a scalar nuisance score.

    Inputs are entries of a positive-semidefinite score covariance matrix;
    nuisance variance must be strictly positive.
    """
    if (
        any(type(x) is not Fraction for x in (target, cross, nuisance))
        or nuisance <= 0
        or target < 0
        or target * nuisance < cross * cross
    ):
        raise ValueError(
            "positive-semidefinite exact score covariance and positive nuisance information required"
        )
    return target - cross * cross / nuisance


def information_bound(information: Fraction) -> Fraction:
    """Return the regular scalar inverse-information bound, refusing zero."""
    if type(information) is not Fraction or information <= 0:
        raise ValueError("strictly positive exact efficient information required")
    return 1 / information
