"""Explicit grid alignment, physical overlap and transfer contracts."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from fractions import Fraction
import math


def aligned_axis(centers: Sequence[float], start: float) -> tuple[int, ...]:
    """Select twelve native centers only when their edges align with one degree."""
    if not math.isfinite(start) or any(not math.isfinite(value) for value in centers):
        raise ValueError("Grid coordinates must be finite")
    if any(a >= b for a, b in zip(centers, centers[1:], strict=False)):
        raise ValueError("Grid centers must be unique and ascending")
    selected = tuple(i for i, value in enumerate(centers) if start < value < start + 1)
    if len(selected) != 12 or any(
        not math.isclose(
            centers[index], start + (offset + 0.5) / 12, rel_tol=0, abs_tol=1e-9
        )
        for offset, index in enumerate(selected)
    ):
        raise ValueError("Grid edges do not align; geometric overlay required")
    return selected


def transfer_uniform(
    total: Fraction, atoms: Mapping[str, Fraction], targets: Sequence[Sequence[str]]
) -> tuple[tuple[Fraction, ...], Fraction]:
    """Transfer on a declared disjoint atomic partition at uniform density."""
    if not isinstance(total, Fraction) or total < 0 or not atoms:
        raise ValueError("A nonnegative amount and source partition are required")
    if any(
        not key or not isinstance(area, Fraction) or area <= 0
        for key, area in atoms.items()
    ):
        raise ValueError("Source atoms require positive exact areas")
    assigned: set[str] = set()
    pieces = []
    for target in targets:
        keys = set(target)
        if len(keys) != len(target) or keys & assigned:
            raise ValueError("Target overlap repeats a source atom")
        if not keys <= atoms.keys():
            raise ValueError("Target references an unknown source atom")
        assigned.update(keys)
        pieces.append(sum((atoms[key] for key in keys), Fraction()))
    source_area = sum(atoms.values(), Fraction())
    return tuple(total * area / source_area for area in pieces), total * (
        source_area - sum(pieces, Fraction())
    ) / source_area


def common_area(
    areas: Sequence[Fraction], first: Sequence[bool], second: Sequence[bool]
) -> Fraction:
    """Compute physical area on the actual intersection of two explicit masks."""
    if not len(areas) == len(first) == len(second):
        raise ValueError("Mask and area identities must share an axis")
    if any(not isinstance(area, Fraction) or area < 0 for area in areas) or any(
        type(item) is not bool for item in (*first, *second)
    ):
        raise ValueError("Masks and physical areas must be valid")
    return sum(
        (
            area
            for area, left, right in zip(areas, first, second, strict=True)
            if left and right
        ),
        Fraction(),
    )


def weighted_fraction(
    values: Sequence[float | None], areas: Sequence[float]
) -> tuple[float, float, float | None]:
    """Keep missing area explicit and withhold a full-support mean if missing."""
    if (
        len(values) != len(areas)
        or not values
        or any(not math.isfinite(a) or a <= 0 for a in areas)
    ):
        raise ValueError("A nonempty positive physical-area axis is required")
    if any(v is not None and (not math.isfinite(v) or not 0 <= v <= 1) for v in values):
        raise ValueError("Values must be unit fractions or missing")
    observed = math.fsum(a for a, v in zip(areas, values, strict=True) if v is not None)
    missing = math.fsum(a for a, v in zip(areas, values, strict=True) if v is None)
    if missing:
        return observed, missing, None
    return (
        observed,
        missing,
        math.fsum(a * v for a, v in zip(areas, values, strict=True) if v is not None)
        / observed,
    )
