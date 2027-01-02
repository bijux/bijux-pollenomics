"""Independent exact check of a finite synthetic geometry certificate."""

from fractions import Fraction

from .geometry_bound import Bound, Cell


def check(cells: tuple[Cell, ...], distance: Fraction, result: Bound) -> bool:
    """Check exact finite bounds, assuming a disjoint partition and valid units.

    This independently checks arithmetic and endpoint consistency, not the
    claimed regularity between endpoints or a physical coordinate system.
    """
    if type(distance) is not Fraction or distance < 0 or type(result) is not Bound:
        return False
    if not cells or any(type(c) is not Cell for c in cells):
        return False
    if any(
        type(c.area) is not Fraction
        or type(c.vegetation) is not Fraction
        or type(c.at_u) is not Fraction
        or type(c.at_v) is not Fraction
        or c.area <= 0
        or not 0 <= c.vegetation <= 1
        or min(c.at_u, c.at_v) < 0
        or type(c.in_a) is not bool
        or type(c.in_b) is not bool
        or (
            c.lipschitz is not None
            and (type(c.lipschitz) is not Fraction or c.lipschitz < 0)
        )
        for c in cells
    ):
        return False
    if len({c.name for c in cells}) != len(cells) or any(
        not isinstance(c.name, str) or not c.name for c in cells
    ):
        return False
    if any(
        c.lipschitz is not None and abs(c.at_u - c.at_v) > distance * c.lipschitz
        for c in cells
    ):
        return False
    before = sum((c.area * c.vegetation * c.at_u for c in cells if c.in_a), Fraction())
    after = sum((c.area * c.vegetation * c.at_v for c in cells if c.in_b), Fraction())
    support = [c.vegetation * c.at_u for c in cells if c.in_a or c.in_b]
    geometry = (max(support) if support else Fraction()) * sum(
        (c.area for c in cells if c.in_a != c.in_b), Fraction()
    )
    if any(c.lipschitz is None for c in cells if c.in_b):
        return result == Bound(abs(after - before), geometry, None, None)
    receiver = sum(
        (
            c.area * c.vegetation * c.lipschitz * distance
            for c in cells
            if c.in_b and c.lipschitz is not None
        ),
        Fraction(),
    )
    return (
        result == Bound(abs(after - before), geometry, receiver, geometry + receiver)
        and abs(after - before) <= geometry + receiver
    )
