"""Checked finite angular response envelopes over retained-mass ranges."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from itertools import groupby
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


@dataclass(frozen=True)
class MassScoreSegment:
    """One exact affine unnormalized-score segment on a closed mass range."""

    lower_mass: Fraction
    upper_mass: Fraction
    slope: Fraction
    intercept: Fraction

    def score_at(self, mass: Fraction) -> Fraction:
        """Evaluate the score, including its zero-mass limit when present."""
        if (
            not isinstance(mass, Fraction)
            or not self.lower_mass <= mass <= self.upper_mass
        ):
            raise ValueError("Mass is outside this exact segment")
        return self.slope * mass + self.intercept


@dataclass(frozen=True)
class MassScoreCurves:
    """Exact minimum and maximum score segments over all feasible masses."""

    total_mass: Fraction
    minimum: tuple[MassScoreSegment, ...]
    maximum: tuple[MassScoreSegment, ...]


def _score_segments(
    capacities: tuple[Fraction, ...],
    coefficients: tuple[Fraction, ...],
    *,
    reverse: bool,
) -> tuple[MassScoreSegment, ...]:
    pairs = sorted(zip(coefficients, capacities, strict=True), reverse=reverse)
    mass = Fraction()
    score = Fraction()
    segments = []
    for coefficient, group in groupby(pairs, key=lambda pair: pair[0]):
        capacity = sum((pair[1] for pair in group), Fraction())
        if capacity == 0:
            continue
        upper = mass + capacity
        segments.append(
            MassScoreSegment(mass, upper, coefficient, score - coefficient * mass)
        )
        score += coefficient * capacity
        mass = upper
    return tuple(segments)


def checked_mass_score_curves(
    capacities: tuple[Fraction, ...],
    coefficients: tuple[Fraction, ...],
    checker: Path,
) -> MassScoreCurves:
    """Construct and check exact finite score segments and their breakpoints.

    Each segment is checked at its positive upper endpoint and midpoint. The
    zero endpoint is an unnormalized-score limit; a normalized response at
    zero mass remains undefined. Sector identity and physical transport remain
    caller premises; Python-to-Lean refinement is not established.
    """
    if not all(isinstance(value, Fraction) for value in capacities):
        raise ValueError("Sector inputs must be exact fractions")
    total = sum(capacities, Fraction())
    full = checked_mask_extremes(capacities, coefficients, total, checker)
    minimum = _score_segments(capacities, coefficients, reverse=False)
    maximum = _score_segments(capacities, coefficients, reverse=True)
    observed = {total: full}
    for segments, direction in ((minimum, "minimum"), (maximum, "maximum")):
        for segment in segments:
            for mass in (
                segment.upper_mass,
                (segment.lower_mass + segment.upper_mass) / 2,
            ):
                if mass not in observed:
                    observed[mass] = checked_mask_extremes(
                        capacities, coefficients, mass, checker
                    )
                actual = getattr(observed[mass], direction)
                if segment.score_at(mass) != actual * mass:
                    raise ValueError(
                        "Checked mass curve differs from its affine segment"
                    )
    return MassScoreCurves(total, minimum, maximum)
