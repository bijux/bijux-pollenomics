"""Finite observed-law comparison for outcome-dependent missingness."""

from fractions import Fraction


def summarize_missingness(
    joint: tuple[tuple[bool, bool, Fraction], ...],
) -> tuple[Fraction, Fraction, Fraction, Fraction, bool | None]:
    """Report observed masses, full mean and no-covariate MAR status.

    Each row is (cereal present, recorded, mass). MAR is unresolved if an
    outcome stratum has no population support. This does not identify the
    actual selection mechanism of any source.
    """
    if (
        not isinstance(joint, tuple)
        or not joint
        or any(
            not isinstance(row, tuple)
            or len(row) != 3
            or type(row[0]) is not bool
            or type(row[1]) is not bool
            or type(row[2]) is not Fraction
            or row[2] < 0
            for row in joint
        )
        or len({(row[0], row[1]) for row in joint}) != len(joint)
        or sum((row[2] for row in joint), Fraction()) != 1
    ):
        raise ValueError("a unique, normalized exact binary joint law is required")
    mass = {(present, recorded): value for present, recorded, value in joint}
    zero = mass.get((False, True), Fraction())
    one = mass.get((True, True), Fraction())
    missing = mass.get((False, False), Fraction()) + mass.get((True, False), Fraction())
    p_one = one + mass.get((True, False), Fraction())
    p_zero = 1 - p_one
    mar = None if not p_one or not p_zero else one / p_one == zero / p_zero
    return zero, one, missing, p_one, mar
