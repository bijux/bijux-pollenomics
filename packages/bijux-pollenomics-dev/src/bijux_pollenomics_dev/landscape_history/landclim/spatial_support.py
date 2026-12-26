"""Explicit grid alignment, physical overlap and transfer contracts."""

from __future__ import annotations

from collections.abc import Sequence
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
    total: Fraction, source_area: Fraction, pieces: Sequence[Fraction]
) -> tuple[tuple[Fraction, ...], Fraction]:
    """Transfer an extensive amount under an explicitly uniform-density model."""
    if (
        not isinstance(total, Fraction)
        or not isinstance(source_area, Fraction)
        or source_area <= 0
        or total < 0
    ):
        raise ValueError("Source amount and area must be nonnegative exact fractions")
    if any(not isinstance(area, Fraction) or area < 0 for area in pieces):
        raise ValueError("Target areas must be nonnegative exact fractions")
    if sum(pieces, Fraction()) > source_area:
        raise ValueError("Target overlap or over-allocation exceeds source area")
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
