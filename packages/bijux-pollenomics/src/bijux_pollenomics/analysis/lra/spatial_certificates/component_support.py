"""Aggregate identified components without filling unobserved categories."""

from collections.abc import Mapping
from fractions import Fraction


def supported_component(
    values: Mapping[str, Fraction | None], members: tuple[str, ...]
) -> Fraction | None:
    """Sum a declared nonempty component only when all members are identified.

    Values are fractions of the same full-cover denominator, not proportions
    reclosed within an observed panel. Membership and denominator qualification
    remain caller-supplied scientific premises. None means unavailable.
    """
    if not values or any(
        not isinstance(key, str)
        or not key.strip()
        or key != key.strip()
        or (value is not None and (type(value) is not Fraction or not 0 <= value <= 1))
        for key, value in values.items()
    ):
        raise ValueError("named categories and nonnegative exact fractions required")
    known = sum((v for v in values.values() if v is not None), Fraction())
    if known > 1 or (all(v is not None for v in values.values()) and known != 1):
        raise ValueError("values must share a feasible full-cover denominator")
    if (
        not members
        or any(not isinstance(x, str) for x in members)
        or len(set(members)) != len(members)
        or any(x not in values for x in members)
    ):
        raise ValueError("declared component members must be distinct known categories")
    if any(values[x] is None for x in members):
        return None
    selected = [values[x] for x in members]
    return sum((value for value in selected if value is not None), Fraction())
