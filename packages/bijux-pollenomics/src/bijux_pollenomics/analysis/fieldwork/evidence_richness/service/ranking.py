"""Shared distance-band scoring and deterministic candidate ranking."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import replace
from typing import TypedDict

from bijux_pollenomics.collection.contracts.models import ContextPointRecord

from ..models import (
    LakeEvidenceBandScore,
    LakeEvidenceCandidate,
    LakeEvidenceRichnessAssessment,
    _DensityCell,
    _PointEvidence,
)
from ..score_policy import score_aggregate
from ..scoring import (
    _band_score_for_radius,
    _build_band_maxima,
    _build_raw_band_metrics,
    _validate_pollen_ownership,
)
from .signals import _build_band_score, _TotalScorePolicy

__all__: list[str] = []


class _CandidateScoreRow(TypedDict):
    candidate: LakeEvidenceCandidate
    aggregate_score: float
    band_scores: tuple[LakeEvidenceBandScore, ...]


_BandTiebreaker = Callable[
    [LakeEvidenceCandidate, LakeEvidenceBandScore, float], tuple[object, ...]
]
_AggregateTiebreaker = Callable[
    [LakeEvidenceCandidate, Sequence[LakeEvidenceBandScore]], tuple[object, ...]
]


def _build_candidate_score_rows(
    *,
    candidates: Sequence[LakeEvidenceCandidate],
    radii_km: tuple[int, ...],
    human_points: Sequence[_PointEvidence],
    animal_points: Sequence[_PointEvidence],
    sead_points: Sequence[ContextPointRecord],
    raa_cells: Sequence[_DensityCell],
    raa_density_admitted: bool,
    aggregate_radius_weights: dict[int, float],
    total_score_policy: _TotalScorePolicy,
    pollen_points: Sequence[ContextPointRecord] | None = None,
    pollen_lake_owners: Sequence[tuple[str, ContextPointRecord]] | None = None,
) -> list[_CandidateScoreRow]:
    if candidates and not any(
        aggregate_radius_weights.get(radius, 0.0) > 0 for radius in radii_km
    ):
        raise ValueError(
            "At least one selected radius must have positive aggregate weight"
        )
    tokens = [candidate.lake_token for candidate in candidates]
    if len(tokens) != len(set(tokens)):
        raise ValueError("Lake candidate owner tokens are duplicated")
    _validate_pollen_ownership(candidates, pollen_points, pollen_lake_owners)
    raw_scores = {
        candidate.lake_token: {
            radius: _build_raw_band_metrics(
                candidate,
                candidates,
                human_points,
                animal_points,
                sead_points,
                raa_cells,
                radius_km=radius,
                pollen_points=pollen_points,
                pollen_lake_owners=pollen_lake_owners,
                ownership_validated=True,
            )
            for radius in radii_km
        }
        for candidate in candidates
    }
    maxima_by_radius = {
        radius: _build_band_maxima(raw_scores, radius_km=radius) for radius in radii_km
    }
    rows: list[_CandidateScoreRow] = []
    for candidate in candidates:
        band_scores = tuple(
            _build_band_score(
                candidate=candidate,
                radius_km=radius,
                raw=raw_scores[candidate.lake_token][radius],
                maxima=maxima_by_radius[radius],
                raa_density_admitted=raa_density_admitted,
                total_score_policy=total_score_policy,
            )
            for radius in radii_km
        )
        rows.append(
            {
                "candidate": candidate,
                "aggregate_score": score_aggregate(
                    ((score.radius_km, score.total_score) for score in band_scores),
                    aggregate_radius_weights,
                ),
                "band_scores": band_scores,
            }
        )
    return rows


def _rank_candidate_score_rows(
    rows: list[_CandidateScoreRow],
    *,
    radii_km: tuple[int, ...],
    band_tiebreaker: _BandTiebreaker,
    aggregate_tiebreaker: _AggregateTiebreaker,
    priority_before_score: bool = False,
) -> tuple[LakeEvidenceRichnessAssessment, ...]:
    def ordering(score: float, priority: tuple[object, ...]) -> tuple[object, ...]:
        if priority_before_score:
            # The final priority field is the deterministic lake label.
            return (*priority[:-1], -score, priority[-1])
        return (-score, *priority)

    for radius in radii_km:

        def band_order(
            row: _CandidateScoreRow, selected_radius: int = radius
        ) -> tuple[object, ...]:
            band = _band_score_for_radius(row["band_scores"], radius_km=selected_radius)
            priority = band_tiebreaker(row["candidate"], band, row["aggregate_score"])
            return (*ordering(band.total_score, priority), row["candidate"].lake_token)

        ordered = sorted(rows, key=band_order)
        for rank, row in enumerate(ordered, start=1):
            row["band_scores"] = tuple(
                replace(score, band_rank=rank) if score.radius_km == radius else score
                for score in row["band_scores"]
            )
    ordered_rows = sorted(
        rows,
        key=lambda row: (
            *ordering(
                row["aggregate_score"],
                aggregate_tiebreaker(row["candidate"], row["band_scores"]),
            ),
            row["candidate"].lake_token,
        ),
    )
    return tuple(
        LakeEvidenceRichnessAssessment(
            candidate=row["candidate"],
            aggregate_rank=rank,
            aggregate_score=row["aggregate_score"],
            band_scores=row["band_scores"],
        )
        for rank, row in enumerate(ordered_rows, start=1)
    )
