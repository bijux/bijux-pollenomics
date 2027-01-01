"""Finite shared-support error bounds for area-weighted tile means."""

from __future__ import annotations

from fractions import Fraction


def weighted_mean(
    areas: tuple[Fraction, ...], values: tuple[Fraction, ...]
) -> Fraction:
    """Return the exact weighted mean on a declared common disjoint support."""
    if (
        not areas
        or len(areas) != len(values)
        or any(not isinstance(a, Fraction) or a < 0 for a in areas)
        or any(not isinstance(v, Fraction) or not 0 <= v <= 1 for v in values)
    ):
        raise ValueError(
            "Nonnegative exact areas and unit cover on a common axis are required"
        )
    total = sum(areas, Fraction())
    if total <= 0:
        raise ValueError("Total area must be positive")
    return sum((a * v for a, v in zip(areas, values, strict=True)), Fraction()) / total


def simplification_error_bound(
    areas: tuple[Fraction, ...],
    values: tuple[Fraction, ...],
    area_errors: tuple[Fraction, ...],
    value_errors: tuple[Fraction, ...],
) -> Fraction:
    """Bound mean change from simultaneous area and value perturbations."""
    original = weighted_mean(areas, values)
    if (
        len(area_errors) != len(areas)
        or len(value_errors) != len(areas)
        or any(
            not isinstance(e, Fraction) or e < 0 for e in (*area_errors, *value_errors)
        )
    ):
        raise ValueError("Nonnegative exact error bounds must match the tile axis")
    minimum_area = sum(areas, Fraction()) - sum(area_errors, Fraction())
    if minimum_area <= 0:
        raise ValueError("Simplified area needs a strictly positive lower bound")
    numerator_error = sum(
        (
            a * dv + da * v + da * dv
            for a, v, da, dv in zip(
                areas, values, area_errors, value_errors, strict=True
            )
        ),
        Fraction(),
    )
    return (numerator_error + original * sum(area_errors, Fraction())) / minimum_area
