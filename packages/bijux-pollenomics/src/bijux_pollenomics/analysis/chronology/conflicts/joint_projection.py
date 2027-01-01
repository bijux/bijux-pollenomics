"""Finite joint chronology projections under explicit relationship constraints."""

from fractions import Fraction
from itertools import product


def constrain_unrelated_event(
    joint: tuple[tuple[Fraction, Fraction], ...],
    admitted_other: tuple[Fraction, ...],
) -> tuple[tuple[Fraction, ...], tuple[Fraction, ...], bool]:
    """Return target projections before and after a constraint and factorization.

    Each pair is an admissible joint state on one caller-declared common scale.
    The third result records whether the supplied finite relation equals the
    Cartesian product of its marginals. An empty second projection indicates
    global inconsistency after filtering, not a certified target date. No
    independence of real source chronologies follows from this finite check.
    """
    if (
        not joint
        or any(
            type(pair) is not tuple
            or len(pair) != 2
            or any(type(value) is not Fraction for value in pair)
            for pair in joint
        )
        or any(type(value) is not Fraction for value in admitted_other)
    ):
        raise ValueError(
            "Nonempty exact joint states and exact allowed ages are required"
        )
    states = set(joint)
    targets = {target for target, _ in states}
    others = {other for _, other in states}
    retained = {target for target, other in states if other in admitted_other}
    factorized = states == set(product(targets, others))
    return tuple(sorted(targets)), tuple(sorted(retained)), factorized
