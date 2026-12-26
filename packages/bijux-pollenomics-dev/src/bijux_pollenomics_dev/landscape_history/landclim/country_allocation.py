"""Exact conditional within-cell allocation bounds for a represented subset."""

from __future__ import annotations

from collections.abc import Sequence
from fractions import Fraction


def bounds(share: Fraction, fraction: Fraction) -> tuple[Fraction, Fraction]:
    """Return sharp represented mass bounds, relative to the whole cell."""
    if not isinstance(share, Fraction) or not isinstance(fraction, Fraction):
        raise ValueError("Shares must be exact fractions")
    if not 0 <= share <= 1 or not 0 <= fraction <= 1:
        raise ValueError("Shares must lie in the unit interval")
    return max(Fraction(0), share + fraction - 1), min(share, fraction)


def validate_joint(
    shares: Sequence[Fraction], fraction: Fraction, inside: Sequence[Fraction]
) -> None:
    """Verify one jointly feasible disjoint-category allocation.

    Unspecified mass is a separate residual category. Each declared category
    must fit inside and outside the subset, and the residual must fit too.
    """
    if len(shares) != len(inside) or not shares:
        raise ValueError("A nonempty common category axis is required")
    if any(not isinstance(value, Fraction) for value in (*shares, *inside)):
        raise ValueError("Category masses must be exact fractions")
    if not isinstance(fraction, Fraction) or not 0 <= fraction <= 1:
        raise ValueError("Subset fraction must lie in the unit interval")
    if any(value < 0 for value in shares) or sum(shares, Fraction()) > 1:
        raise ValueError("Disjoint category shares exceed whole-cell mass")
    if any(
        not lo <= value <= hi
        for (lo, hi), value in zip(
            (bounds(share, fraction) for share in shares), inside, strict=True
        )
    ):
        raise ValueError("A category allocation is infeasible")
    residual_inside = fraction - sum(inside, Fraction())
    residual = 1 - sum(shares, Fraction())
    if (
        not bounds(residual, fraction)[0]
        <= residual_inside
        <= bounds(residual, fraction)[1]
    ):
        raise ValueError("Joint allocations cannot fit the shared subset")


def extremal_witness(
    shares: Sequence[Fraction], fraction: Fraction, target: int, *, maximum: bool
) -> tuple[Fraction, ...]:
    """Construct a jointly feasible allocation attaining one marginal endpoint."""
    if (
        not shares
        or any(not isinstance(value, Fraction) or value < 0 for value in shares)
        or sum(shares, Fraction()) > 1
        or type(target) is not int
        or not 0 <= target < len(shares)
        or type(maximum) is not bool
    ):
        raise ValueError("Invalid disjoint categories or target")
    categories = [*shares, 1 - sum(shares, Fraction())]
    limits = [bounds(share, fraction) for share in categories]
    assigned = [low for low, _ in limits]
    assigned[target] = limits[target][1 if maximum else 0]
    remaining = fraction - sum(assigned, Fraction())
    for index, (_, high) in enumerate(limits):
        if index != target:
            added = min(remaining, high - assigned[index])
            assigned[index] += added
            remaining -= added
    if remaining != 0:
        raise ValueError("Marginal endpoint cannot be attained jointly")
    result = tuple(assigned[:-1])
    validate_joint(shares, fraction, result)
    return result


def group_witness(
    shares: Sequence[Fraction],
    fraction: Fraction,
    members: Sequence[int],
    *,
    maximum: bool,
) -> tuple[Fraction, ...]:
    """Attain one group bound while preserving all disjoint categories."""
    if (
        not shares
        or any(not isinstance(value, Fraction) or value < 0 for value in shares)
        or sum(shares, Fraction()) > 1
        or not members
        or len(set(members)) != len(members)
        or any(
            type(index) is not int or not 0 <= index < len(shares) for index in members
        )
        or type(maximum) is not bool
    ):
        raise ValueError("Invalid disjoint categories or group")
    group = sum((shares[index] for index in members), Fraction())
    group_inside = bounds(group, fraction)[int(maximum)]
    complement = 1 - group
    complement_inside = fraction - group_inside
    result = tuple(
        share * group_inside / group
        if index in members and group
        else share * complement_inside / complement
        if index not in members and complement
        else Fraction()
        for index, share in enumerate(shares)
    )
    validate_joint(shares, fraction, result)
    return result
