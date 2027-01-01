"""Exact production and independent preservation thinning controls."""

from fractions import Fraction


def observed_intensity(production: Fraction, survival: Fraction) -> Fraction:
    """Return the intensity of a Poisson process after independent thinning."""
    if (
        not isinstance(production, Fraction)
        or not isinstance(survival, Fraction)
        or production < 0
        or not 0 <= survival <= 1
    ):
        raise ValueError("production must be nonnegative and survival in [0, 1]")
    return production * survival


def compatible_survival(observed: Fraction, production: Fraction) -> Fraction | None:
    """Return a compatible survival, or None when no survival can reproduce it.

    For zero production and observation, the returned 1 is a witness; every
    survival value in [0, 1] is compatible.
    """
    if (
        not isinstance(observed, Fraction)
        or not isinstance(production, Fraction)
        or observed < 0
        or production < 0
    ):
        raise ValueError("intensities must be nonnegative exact fractions")
    if observed > production:
        return None
    if production == 0:
        return Fraction(1)
    return observed / production


def calibrated_production(observed: Fraction, survival: Fraction) -> Fraction:
    """Identify production only with independently known positive survival."""
    if (
        not isinstance(observed, Fraction)
        or not isinstance(survival, Fraction)
        or observed < 0
        or not 0 < survival <= 1
    ):
        raise ValueError("identification requires positive known survival")
    return observed / survival
