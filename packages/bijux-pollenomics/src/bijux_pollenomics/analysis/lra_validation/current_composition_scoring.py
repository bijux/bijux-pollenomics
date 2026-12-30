"""Explicit current scoring with numerical composition-admission evidence.

Weighted evidence verifies only the supplied count construction. Source owners
remain responsible for authenticating the operands and selecting the profile.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction

from .composition_admission import admit_direct_composition, admit_weighted_counts
from .metrics import (
    CompositionScore,
    hellinger_distance,
    score_pollen,
    score_vegetation,
)


@dataclass(frozen=True)
class CurrentScore:
    """Score and exact signed represented-mass residual of its prediction."""

    score: CompositionScore
    prediction_mass_residual: Fraction
    prediction_component_error_bound: Fraction | None
    admission_profile: str


def score_direct_vegetation(
    prediction: Mapping[str, float], observation: Mapping[str, float | None]
) -> CurrentScore:
    """Score directly rounded inputs, retaining their prediction residual."""
    residual = admit_direct_composition(prediction)
    if all(value is not None for value in observation.values()):
        admit_direct_composition(
            {key: value for key, value in observation.items() if value is not None}
        )
    return CurrentScore(
        score_vegetation(prediction, observation),
        residual,
        None,
        "direct-rounding-outer.v1",
    )


@dataclass(frozen=True)
class CurrentDistance:
    """Distance and exact represented-mass residuals on both input axes."""

    value: float
    prediction_mass_residual: Fraction
    observation_mass_residual: Fraction
    admission_profile: str


def hellinger_direct(
    prediction: Mapping[str, float], observation: Mapping[str, float]
) -> CurrentDistance:
    """Refuse compositions incompatible with declared direct rounding."""
    prediction_residual = admit_direct_composition(prediction)
    observation_residual = admit_direct_composition(observation)
    return CurrentDistance(
        hellinger_distance(prediction, observation),
        prediction_residual,
        observation_residual,
        "direct-rounding-outer.v1",
    )


def score_direct_pollen(
    prediction: Mapping[str, float], observation: Mapping[str, int | None]
) -> CurrentScore:
    """Score directly rounded predictions against exact observed counts."""
    residual = admit_direct_composition(prediction)
    return CurrentScore(
        score_pollen(prediction, observation),
        residual,
        None,
        "direct-rounding-outer.v1",
    )


def score_weighted_pollen(
    prediction: Mapping[str, float],
    observation: Mapping[str, int | None],
    *,
    counts: Mapping[str, Mapping[str, int]],
    weights: Mapping[str, float],
) -> CurrentScore:
    """Score a verified binary64 count mixture; provenance remains with its owner."""
    admitted = admit_weighted_counts(prediction, counts=counts, weights=weights)
    return CurrentScore(
        score_pollen(prediction, observation),
        admitted.signed_mass_residual,
        admitted.absolute_component_error,
        admitted.profile,
    )
