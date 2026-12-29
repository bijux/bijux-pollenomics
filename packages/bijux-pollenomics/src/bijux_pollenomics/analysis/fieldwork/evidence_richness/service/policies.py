"""Explicit score weights and ranking policy for each candidate authority."""

from __future__ import annotations

from collections.abc import Sequence

from ..models import LakeEvidenceBandScore, LakeEvidenceCandidate
from ..score_policy import (
    POLLEN_SCORE_POLICY,
    SVAR_SCORE_POLICY,
    LakeBandSignals,
    score_band,
)
from ..scoring import _svar_aggregate_priority_key, _svar_band_priority_key

__all__: list[str] = []


def _pollen_total_score(
    candidate: LakeEvidenceCandidate, signals: LakeBandSignals
) -> float:
    return score_band(
        POLLEN_SCORE_POLICY.signals(candidate, signals), POLLEN_SCORE_POLICY.components
    )


def _svar_total_score(
    candidate: LakeEvidenceCandidate, signals: LakeBandSignals
) -> float:
    return score_band(
        SVAR_SCORE_POLICY.signals(candidate, signals), SVAR_SCORE_POLICY.components
    )


def _pollen_band_tiebreaker(
    candidate: LakeEvidenceCandidate,
    band_score: LakeEvidenceBandScore,
    aggregate_score: float,
) -> tuple[object, ...]:
    del band_score
    return (-aggregate_score, candidate.lake_label)


def _pollen_aggregate_tiebreaker(
    candidate: LakeEvidenceCandidate,
    band_scores: Sequence[LakeEvidenceBandScore],
) -> tuple[object, ...]:
    return (-band_scores[0].total_score, candidate.lake_label)


def _svar_band_tiebreaker(
    candidate: LakeEvidenceCandidate,
    band_score: LakeEvidenceBandScore,
    aggregate_score: float,
) -> tuple[object, ...]:
    del aggregate_score
    return _svar_band_priority_key(candidate, band_score)


def _svar_aggregate_tiebreaker(
    candidate: LakeEvidenceCandidate,
    band_scores: Sequence[LakeEvidenceBandScore],
) -> tuple[object, ...]:
    return _svar_aggregate_priority_key(candidate, band_scores)
