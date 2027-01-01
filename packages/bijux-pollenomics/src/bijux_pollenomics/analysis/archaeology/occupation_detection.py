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


@dataclass(frozen=True)
class PhaseDuration:
    """A modeled duration for one declared physical site and phase."""

    site_id: str
    phase_id: str
    duration: int

    def __post_init__(self) -> None:
        PhaseObservation(self.site_id, self.phase_id, False)
        if not isinstance(self.phase_id, str) or not self.phase_id.strip():
            raise ValueError("a qualified phase identity is required")
        if type(self.duration) is not int or self.duration <= 0:
            raise ValueError("duration must be a positive integer")


@dataclass(frozen=True)
class RosterCandidate:
    """One model and a complete, jointly represented phase assignment."""

    model: OccupationModel
    assignments: tuple[PhaseDuration, ...]


@dataclass(frozen=True)
class RosterBounds:
    """Sharp endpoints with complete, attaining phase assignments."""

    minimum: Fraction
    maximum: Fraction
    minimum_witness: RosterCandidate
    maximum_witness: RosterCandidate


def roster_permanent_bounds(
    roster: tuple[PhaseObservation, ...],
    candidates: tuple[RosterCandidate, ...],
    *,
    observed_probability: Fraction,
) -> RosterBounds:
    """Bound over candidates that each represent the same complete phase roster.

    Roster identity is not source authentication. The observed probability is
    separately supplied; individual detection flags do not establish it.
    Detection flags are conditionally independent Bernoulli observations given
    each candidate phase state; impossible flag patterns are excluded.
    """
    if not roster or any(not isinstance(item, PhaseObservation) for item in roster):
        raise ValueError("a nonempty physical site and phase roster is required")
    if any(not item.phase_qualified for item in roster):
        raise ValueError("unqualified phase identity cannot enter a complete roster")
    keys = tuple((item.site_id, item.phase_id) for item in roster)
    if len(set(keys)) != len(keys):
        raise ValueError("duplicate site and phase identity")
    if not candidates or any(
        not isinstance(item, RosterCandidate) for item in candidates
    ):
        raise ValueError("a nonempty represented candidate family is required")
    models = []
    supported_candidates = []
    flags = {(item.site_id, item.phase_id): item.detected for item in roster}
    for candidate in candidates:
        if not isinstance(candidate.model, OccupationModel) or any(
            not isinstance(item, PhaseDuration) for item in candidate.assignments
        ):
            raise ValueError("each candidate needs a model and qualified assignments")
        assigned = tuple(
            (item.site_id, item.phase_id) for item in candidate.assignments
        )
        if len(set(assigned)) != len(assigned) or set(assigned) != set(keys):
            raise ValueError("candidate assignments must match the roster exactly once")
        if any(
            item.duration
            not in (
                candidate.model.seasonal_duration,
                candidate.model.permanent_duration,
            )
            for item in candidate.assignments
        ):
            raise ValueError(
                "candidate durations must use the declared two-state model"
            )
        count = sum(
            item.duration >= candidate.model.permanent_threshold
            for item in candidate.assignments
        )
        if Fraction(count, len(keys)) != candidate.model.permanent_fraction:
            raise ValueError(
                "candidate permanent fraction differs from its complete phase roster"
            )
        supported = True
        for item in candidate.assignments:
            detection = (
                candidate.model.permanent_detection
                if item.duration >= candidate.model.permanent_threshold
                else candidate.model.seasonal_detection
            )
            detected = flags[(item.site_id, item.phase_id)]
            if (detected and detection == 0) or (not detected and detection == 1):
                supported = False
                break
        if supported:
            models.append(candidate.model)
            supported_candidates.append(candidate)
    if not supported_candidates:
        raise ValueError("no candidate supports the observed detection flags")
    bounds = permanent_bounds(tuple(models), observed_probability=observed_probability)
    lower = next(
        candidate
        for candidate in supported_candidates
        if candidate.model == bounds.minimum_witness
    )
    upper = next(
        candidate
        for candidate in supported_candidates
        if candidate.model == bounds.maximum_witness
    )
    return RosterBounds(bounds.minimum, bounds.maximum, lower, upper)
