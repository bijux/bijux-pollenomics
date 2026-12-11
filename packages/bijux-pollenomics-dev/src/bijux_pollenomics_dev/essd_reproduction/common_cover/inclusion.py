"""Describe owner contributions to the retained corrected-count pool."""

from __future__ import annotations

from collections.abc import Sequence
from fractions import Fraction
from typing import Any


def compare(
    owners: Sequence[str], masses: Sequence[Sequence[Fraction]], removed: str
) -> dict[str, Any]:
    """Compare an inclusive closure and a hypothetical owner-excluded closure.

    The exact calculation is conditional on a common taxon axis and nonnegative
    already-corrected masses. It is not a held-out prediction or field result.
    """
    if (
        not owners
        or any(
            type(owner) is not str or not owner or owner.strip() != owner
            for owner in owners
        )
        or len(set(owners)) != len(owners)
        or len(masses) != len(owners)
    ):
        raise ValueError("Distinct owner identities and matching mass rows required")
    if removed not in owners:
        raise ValueError("Selected owner is absent")
    size = len(masses[0])
    if size == 0 or any(
        len(row) != size or any(not isinstance(v, Fraction) or v < 0 for v in row)
        for row in masses
    ):
        raise ValueError(
            "Nonnegative corrected masses on a common nonempty axis required"
        )
    included = [sum((row[i] for row in masses), Fraction()) for i in range(size)]
    target = list(masses[owners.index(removed)])
    remaining = [a - b for a, b in zip(included, target, strict=True)]
    total, remainder, target_total = sum(included), sum(remaining), sum(target)
    if total <= 0 or remainder <= 0:
        raise ValueError("Positive included and remaining mass required")
    pooled = [v / total for v in included]
    leave_out = [v / remainder for v in remaining]
    fraction = target_total / total
    distance = sum(
        (abs(a - b) for a, b in zip(pooled, leave_out, strict=True)), Fraction()
    )
    return {
        "inclusive": pooled,
        "without_owner": leave_out,
        "owner_mass_fraction": fraction,
        "l1_distance": distance,
        "l1_upper_bound": 2 * fraction,
    }
