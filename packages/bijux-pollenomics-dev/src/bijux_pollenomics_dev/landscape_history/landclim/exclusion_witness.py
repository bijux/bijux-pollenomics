"""Minimum-cardinality exclusion witnesses for fixed weighted changes."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class CellChange:
    """One fixed-support cell, with exact represented weight and change."""

    key: str
    weight: Fraction
    change: Fraction


def minimum_exclusion(rows: tuple[CellChange, ...]) -> tuple[str, ...] | None:
    """Find the smallest deletion that strictly reverses the weighted sign.

    For a negative total, deleting the most negative contributions first
    maximizes the remaining total at each deletion count; the positive case
    is symmetric. An exact zero is not a sign reversal. The retained support
    must remain nonempty. Keys settle ties deterministically. ``None`` means
    either the original total is zero or no strict reversal is possible;
    callers must distinguish these cases using the original total.
    """
    if not rows or any(
        not row.key
        or not isinstance(row.weight, Fraction)
        or not isinstance(row.change, Fraction)
        or row.weight <= 0
        for row in rows
    ):
        raise ValueError("Cells require nonempty keys and positive weights")
    if len({row.key for row in rows}) != len(rows):
        raise ValueError("Duplicate cell identity")
    total = sum((row.weight * row.change for row in rows), Fraction())
    if total == 0:
        return None
    direction = 1 if total > 0 else -1
    ordered = sorted(
        rows, key=lambda row: (-direction * row.weight * row.change, row.key)
    )
    removed: list[str] = []
    for row in ordered[:-1]:
        total -= row.weight * row.change
        removed.append(row.key)
        if direction * total < 0:
            return tuple(removed)
    return None
