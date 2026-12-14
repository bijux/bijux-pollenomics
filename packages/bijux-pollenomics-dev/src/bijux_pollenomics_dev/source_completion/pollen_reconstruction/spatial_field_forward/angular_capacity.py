"""Repair exact finite angular allocations after transport capacity changes."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction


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
