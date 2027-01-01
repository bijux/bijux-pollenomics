"""Exact geometric atom accounting and normalized kernel overlap."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Coverage:
    """Geographic union, summed support, and repeated area in square units."""

    union: Fraction
    summed: Fraction
    repeated: Fraction


def coverage(
    areas: tuple[Fraction, ...], supports: tuple[tuple[bool, ...], ...]
) -> Coverage:
    """Count each disjoint atom once for union and once per containing support."""
    if not areas or any(type(a) is not Fraction or a <= 0 for a in areas):
        raise ValueError("positive exact atom areas are required")
    if not supports or any(
        len(row) != len(areas) or any(type(v) is not bool for v in row)
        for row in supports
    ):
        raise ValueError("nonempty supports must align with the atom areas")
    multiplicities = tuple(sum(row[j] for row in supports) for j in range(len(areas)))
    union = sum(
        (a for a, m in zip(areas, multiplicities, strict=True) if m), Fraction()
    )
    summed = sum(
        (a * m for a, m in zip(areas, multiplicities, strict=True)), Fraction()
    )
    return Coverage(union, summed, summed - union)


def kernel_overlap(
    areas: tuple[Fraction, ...], left: tuple[Fraction, ...], right: tuple[Fraction, ...]
) -> Fraction:
    """Integrate the smaller of two nonnegative, area-normalized atom densities."""
    if not areas or any(type(a) is not Fraction or a <= 0 for a in areas):
        raise ValueError("positive exact atom areas are required")
    if any(
        not isinstance(k, tuple)
        or len(k) != len(areas)
        or any(type(v) is not Fraction or v < 0 for v in k)
        for k in (left, right)
    ):
        raise ValueError("kernel densities must align with the atom areas")
    if any(
        sum((a * v for a, v in zip(areas, k, strict=True)), Fraction()) != 1
        for k in (left, right)
    ):
        raise ValueError("each density must integrate to one")
    return sum(
        (a * min(x, y) for a, x, y in zip(areas, left, right, strict=True)), Fraction()
    )
