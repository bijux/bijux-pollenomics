"""Finite occupation-duration models under declared detection assumptions."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class OccupationModel:
    """Binary seasonal/permanent population and duration-specific detection.

    Durations share a declared unit. A threshold qualifies long but not short
    duration. Detection probabilities are conditional on those durations;
    their calibration is an external scientific assumption.
    """

    seasonal_duration: int
    permanent_duration: int
    permanent_threshold: int
    permanent_fraction: Fraction
    seasonal_detection: Fraction
    permanent_detection: Fraction

    def __post_init__(self) -> None:
        if (
            any(
                type(x) is not int
                for x in (
                    self.seasonal_duration,
                    self.permanent_duration,
                    self.permanent_threshold,
                )
            )
            or not 0
            < self.seasonal_duration
            < self.permanent_threshold
            <= self.permanent_duration
            or any(
                not isinstance(x, Fraction) or not 0 <= x <= 1
                for x in (
                    self.permanent_fraction,
                    self.seasonal_detection,
                    self.permanent_detection,
                )
            )
            or self.seasonal_detection > self.permanent_detection
        ):
            raise ValueError("invalid durations, threshold or detection probabilities")

    @property
    def observation_probability(self) -> Fraction:
        """Probability of recording a site under the represented model."""
        p = self.permanent_fraction
        return (1 - p) * self.seasonal_detection + p * self.permanent_detection


@dataclass(frozen=True)
class Bounds:
    """Sharp bounds and attaining witnesses within the declared finite family."""

    minimum: Fraction
    maximum: Fraction
    minimum_witness: OccupationModel
    maximum_witness: OccupationModel


def permanent_bounds(
    candidates: tuple[OccupationModel, ...], *, observed_probability: Fraction
) -> Bounds:
    """Solve over the complete supplied finite family, or refuse incompatibility.

    The probability is a theoretical or independently calibrated law, not an
    unqualified sample fraction. Sharpness is only over the supplied family.
    """
    if (
        not isinstance(observed_probability, Fraction)
        or not 0 <= observed_probability <= 1
    ):
        raise ValueError("observed probability must be an exact value in [0, 1]")
    if not candidates or any(not isinstance(c, OccupationModel) for c in candidates):
        raise ValueError("a nonempty declared model family is required")
    feasible = tuple(
        c for c in candidates if c.observation_probability == observed_probability
    )
    if not feasible:
        raise ValueError("observation is incompatible with the declared family")
    lower = min(feasible, key=lambda c: c.permanent_fraction)
    upper = max(feasible, key=lambda c: c.permanent_fraction)
    return Bounds(lower.permanent_fraction, upper.permanent_fraction, lower, upper)


@dataclass(frozen=True)
class PhaseObservation:
    """Source-qualified physical site and phase labels are distinct axes."""

    site_id: str
    phase_id: str | None
    detected: bool

    def __post_init__(self) -> None:
        if (
            not isinstance(self.site_id, str)
            or not self.site_id.strip()
            or (
                self.phase_id is not None
                and (not isinstance(self.phase_id, str) or not self.phase_id.strip())
            )
            or type(self.detected) is not bool
        ):
            raise ValueError(
                "site, optional phase and detection status must be explicit"
            )

    @property
    def phase_qualified(self) -> bool:
        """Whether a phase identity was supplied; this does not establish duration."""
        return self.phase_id is not None
