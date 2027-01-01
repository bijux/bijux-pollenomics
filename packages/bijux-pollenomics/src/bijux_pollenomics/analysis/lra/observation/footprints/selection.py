"""Finite weighted union coverage and greedy receiver selection."""

from fractions import Fraction


def weighted_union(
    areas: tuple[Fraction, ...],
    supports: tuple[tuple[bool, ...], ...],
    selected: tuple[int, ...],
) -> Fraction:
    """Count each weighted atom once, regardless of footprint multiplicity."""
    if (
        not areas
        or any(not isinstance(a, Fraction) or a < 0 for a in areas)
        or any(
            len(s) != len(areas) or any(type(x) is not bool for x in s)
            for s in supports
        )
    ):
        raise ValueError("aligned supports and nonnegative exact atom weights required")
    if any(type(i) is not int or not 0 <= i < len(supports) for i in selected) or len(
        set(selected)
    ) != len(selected):
        raise ValueError("selected receiver indices must be distinct and valid")
    return sum(
        (a for j, a in enumerate(areas) if any(supports[i][j] for i in selected)),
        Fraction(0),
    )


def greedy_coverage(
    areas: tuple[Fraction, ...], supports: tuple[tuple[bool, ...], ...], count: int
) -> tuple[int, ...]:
    """Select by maximum added union area, breaking ties by receiver index."""
    if type(count) is not int or not 0 <= count <= len(supports):
        raise ValueError("selection count must lie within the receiver roster")
    weighted_union(areas, supports, ())
    chosen: tuple[int, ...] = ()
    for _ in range(count):
        remaining = tuple(i for i in range(len(supports)) if i not in chosen)
        best = max(
            remaining, key=lambda i: (weighted_union(areas, supports, (*chosen, i)), -i)
        )
        chosen += (best,)
    return chosen
