"""Component and distance-band policy for lake evidence scores."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from .metrics import _weighted_average
from .models import (
    _AGGREGATE_RADIUS_WEIGHTS,
    _SVAR_AGGREGATE_RADIUS_WEIGHTS,
    LakeEvidenceCandidate,
)


@dataclass(frozen=True)
class LakeBandSignals:
    """Effective radius-dependent inputs shared by scoring and sensitivity."""

    nearby_pollen: float
    human: float
    animal: float
    archaeology: float
    diversity: float


@dataclass(frozen=True)
class LakeScorePolicy:
    """Ordered component weights and aggregate distance-band weights."""

    candidate_source: str
    components: tuple[tuple[str, float], ...]
    radius_weights: tuple[tuple[int, float], ...]
    blends_direct_pollen: bool = False

    def signals(
        self, candidate: LakeEvidenceCandidate, band: LakeBandSignals
    ) -> dict[str, float]:
        """Project exactly the effective components of the owning producer."""
        direct = candidate.direct_pollen_signal
        if self.blends_direct_pollen:
            direct = _weighted_average(
                (direct, 0.65),
                (min(1.0, candidate.direct_pollen_source_count / 2.0), 0.35),
            )
        return {
            "direct_pollen_signal": direct,
            "nearby_pollen_signal": band.nearby_pollen,
            "human_adna_signal": band.human,
            "archaeology_signal": band.archaeology,
            "domesticated_animal_signal": band.animal,
            "evidence_diversity_signal": band.diversity,
            "lake_sampling_fit": candidate.lake_sampling_fit,
        }

    def weights_at(self, radii: Iterable[int]) -> dict[int, float]:
        """Project the producer's unrenormalized weights onto the active radii."""
        weights = dict(self.radius_weights)
        return {radius: weights.get(radius, 0.0) for radius in radii}


POLLEN_SCORE_POLICY = LakeScorePolicy(
    "pollen_candidate_points",
    (
        ("direct_pollen_signal", 0.20),
        ("nearby_pollen_signal", 0.10),
        ("archaeology_signal", 0.25),
        ("human_adna_signal", 0.20),
        ("domesticated_animal_signal", 0.15),
        ("evidence_diversity_signal", 0.10),
    ),
    tuple(_AGGREGATE_RADIUS_WEIGHTS.items()),
)
SVAR_SCORE_POLICY = LakeScorePolicy(
    "svar_lake_registry",
    (
        ("human_adna_signal", 0.59),
        ("direct_pollen_signal", 0.14),
        ("nearby_pollen_signal", 0.07),
        ("archaeology_signal", 0.07),
        ("domesticated_animal_signal", 0.04),
        ("evidence_diversity_signal", 0.02),
        ("lake_sampling_fit", 0.07),
    ),
    tuple(_SVAR_AGGREGATE_RADIUS_WEIGHTS.items()),
    blends_direct_pollen=True,
)


def score_policy(candidate_source: object) -> LakeScorePolicy:
    """Use only the scoring policy declared by an admitted candidate source."""
    for policy in (POLLEN_SCORE_POLICY, SVAR_SCORE_POLICY):
        if candidate_source == policy.candidate_source:
            return policy
    raise ValueError("Unsupported lake candidate scoring policy")


def score_band(
    signals: Mapping[str, float], components: Iterable[tuple[str, float]]
) -> float:
    """Round once after accumulating terms in producer order."""
    total = 0.0
    for name, weight in components:
        total += signals[name] * weight
    return round(total, 4)


def score_aggregate(
    bands: Iterable[tuple[int, float]], weights: Mapping[int, float]
) -> float:
    """Weight the rounded bands and round once at the aggregate boundary."""
    return round(sum(score * weights.get(radius, 0.0) for radius, score in bands), 4)
