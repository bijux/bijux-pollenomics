"""Repair exact finite angular allocations after transport capacity changes."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

from .angular_mask import MaskExtremes, checked_mask_extremes


@dataclass(frozen=True)
class CapacityRepair:
    """A same-axis allocation and the mass moved into spare capacity."""

    allocation: tuple[Fraction, ...]
    moved: Fraction


def repair_allocation(
    original: tuple[Fraction, ...],
    changed: tuple[Fraction, ...],
    selected: tuple[Fraction, ...],
) -> CapacityRepair:
    """Preserve selected mass by replacing clipped mass in spare sectors.

    The caller must keep sector identities aligned. Unequal total capacities
    are permitted when the selected mass fits the changed capacities.
    """
    if not original or len(original) != len(changed) or len(original) != len(selected):
        raise ValueError("Capacities and selections require the same nonempty axis")
    if not all(isinstance(v, Fraction) for v in (*original, *changed, *selected)):
        raise ValueError("Capacity inputs must be exact fractions")
    if any(value < 0 for value in (*original, *changed, *selected)):
        raise ValueError("Capacities and selections must be nonnegative")
    if any(value > cap for value, cap in zip(selected, original, strict=True)):
        raise ValueError("Selection exceeds original capacity")
    mass = sum(selected, Fraction())
    if mass > sum(changed, Fraction()):
        raise ValueError("Selection exceeds changed total capacity")
    result = [min(value, cap) for value, cap in zip(selected, changed, strict=True)]
    moved = mass - sum(result, Fraction())
    remaining = moved
    for index, cap in enumerate(changed):
        extra = min(cap - result[index], remaining)
        result[index] += extra
        remaining -= extra
    if remaining:
        raise AssertionError("Feasible capacity repair did not preserve mass")
    return CapacityRepair(tuple(result), moved)


@dataclass(frozen=True)
class CapacitySensitivity:
    """Checked extrema and directional bounds for one capacity change."""

    original: MaskExtremes
    changed: MaskExtremes
    removed: Fraction
    added: Fraction
    maximum_lower: Fraction
    maximum_upper: Fraction
    minimum_lower: Fraction
    minimum_upper: Fraction


def checked_capacity_sensitivity(
    original: tuple[Fraction, ...],
    changed: tuple[Fraction, ...],
    coefficients: tuple[Fraction, ...],
    retained: Fraction,
    checker: Path,
) -> CapacitySensitivity:
    """Compare checked finite optima under a same-axis capacity change.

    Both capacities and coefficients describe the same ordered sectors. Their
    physical identity and relation to a continuous transport measure remain
    caller premises.
    """
    before = checked_mask_extremes(original, coefficients, retained, checker)
    after = checked_mask_extremes(changed, coefficients, retained, checker)
    removed = sum(
        (max(a - b, Fraction()) for a, b in zip(original, changed, strict=True)),
        Fraction(),
    )
    added = sum(
        (max(b - a, Fraction()) for a, b in zip(original, changed, strict=True)),
        Fraction(),
    )
    score_range = max(coefficients) - min(coefficients)
    result = CapacitySensitivity(
        original=before,
        changed=after,
        removed=removed,
        added=added,
        maximum_lower=before.maximum - score_range * removed / retained,
        maximum_upper=before.maximum + score_range * added / retained,
        minimum_lower=before.minimum - score_range * added / retained,
        minimum_upper=before.minimum + score_range * removed / retained,
    )
    if not (
        result.maximum_lower <= after.maximum <= result.maximum_upper
        and result.minimum_lower <= after.minimum <= result.minimum_upper
    ):
        raise ValueError("Checked capacity extrema exceed the directional bounds")
    return result
