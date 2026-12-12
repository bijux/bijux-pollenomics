"""Exact response correction for a declared, not necessarily biological group."""

from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class GroupCorrection:
    """Unclosed constituent and grouped masses on a caller-declared axis."""

    constituent_mass: Fraction
    fixed_group_mass: Fraction
    effective_denominator: Fraction
    fixed_preserves_every_composition: bool


def grouped_correction(
    counts: Sequence[Fraction],
    denominators: Sequence[Fraction],
    members: Sequence[int],
    fixed_denominator: Fraction,
) -> GroupCorrection:
    """Compare correction orders for a nonempty positive-count group.

    The caller owns taxon identity and the admissibility of group membership.
    Denominators combine the positive PPE and deposition responses. This
    calculation does not validate taxonomy or a model's physical assumptions.
    """
    if not counts or len(counts) != len(denominators):
        raise ValueError("Counts and responses require one nonempty ordered axis")
    if any(
        type(value) is not Fraction
        for value in (*counts, *denominators, fixed_denominator)
    ):
        raise TypeError("Counts and responses must be exact Fractions")
    if (
        any(value < 0 for value in counts)
        or any(value <= 0 for value in denominators)
        or fixed_denominator <= 0
    ):
        raise ValueError("Counts must be nonnegative and responses positive")
    if (
        not members
        or any(type(i) is not int or i < 0 or i >= len(counts) for i in members)
        or len(set(members)) != len(members)
    ):
        raise ValueError("Group membership must contain unique supported indices")
    total = sum((counts[i] for i in members), Fraction())
    if total == 0:
        raise ValueError("Effective denominator requires positive group count")
    mass = sum((counts[i] / denominators[i] for i in members), Fraction())
    return GroupCorrection(
        constituent_mass=mass,
        fixed_group_mass=total / fixed_denominator,
        effective_denominator=total / mass,
        fixed_preserves_every_composition=all(
            denominators[i] == fixed_denominator for i in members
        ),
    )
