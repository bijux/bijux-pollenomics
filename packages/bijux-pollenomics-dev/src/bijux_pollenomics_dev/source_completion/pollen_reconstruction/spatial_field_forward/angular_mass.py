"""Checked finite angular response envelopes over retained-mass ranges."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

from .angular_mask import MaskExtremes, checked_mask_extremes


@dataclass(frozen=True)
class MassEnvelope:
    """Sharp response range and checked extrema at both mass endpoints."""

    minimum_mass: Fraction
    maximum_mass: Fraction
    at_minimum_mass: MaskExtremes
    at_maximum_mass: MaskExtremes
    minimum: Fraction
    maximum: Fraction


def checked_mass_envelope(
    capacities: tuple[Fraction, ...],
    coefficients: tuple[Fraction, ...],
    minimum_mass: Fraction,
    maximum_mass: Fraction,
    checker: Path,
) -> MassEnvelope:
    """Bound checked finite response means across a closed mass interval.

    The lower endpoint attains both bounds, potentially with different masks.
    The sector axis and its relation to physical transport remain caller
    premises; this does not establish continuous geometry.
    """
    if not isinstance(minimum_mass, Fraction) or not isinstance(maximum_mass, Fraction):
        raise ValueError("Mass endpoints must be exact fractions")
    if minimum_mass > maximum_mass:
        raise ValueError("Mass interval endpoints are reversed")
    low = checked_mask_extremes(capacities, coefficients, minimum_mass, checker)
    high = (
        low
        if maximum_mass == minimum_mass
        else checked_mask_extremes(capacities, coefficients, maximum_mass, checker)
    )
    if low.minimum > high.minimum or low.maximum < high.maximum:
        raise ValueError("Checked mass extrema violate the response envelope")
    return MassEnvelope(
        minimum_mass=minimum_mass,
        maximum_mass=maximum_mass,
        at_minimum_mass=low,
        at_maximum_mass=high,
        minimum=low.minimum,
        maximum=low.maximum,
    )
