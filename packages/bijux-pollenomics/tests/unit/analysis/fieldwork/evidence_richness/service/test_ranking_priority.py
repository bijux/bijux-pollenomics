"""Controls for the declared human-first SVAR ordering."""

from dataclasses import dataclass
from types import SimpleNamespace

from bijux_pollenomics.analysis.fieldwork.evidence_richness.service.ranking import (
    _rank_candidate_score_rows,
)


@dataclass(frozen=True)
class Band:
    radius_km: int
    total_score: float
    band_rank: int = 0


def test_human_coverage_precedes_score_and_score_breaks_support_ties() -> None:
    candidates = [
        SimpleNamespace(lake_label="Alpha", coverage=9),
        SimpleNamespace(lake_label="Beta", coverage=10),
        SimpleNamespace(lake_label="Gamma", coverage=10),
    ]
    scores = (0.7136, 0.6640, 0.7)
    rows = [
        {
            "candidate": candidate,
            "aggregate_score": score,
            "band_scores": (Band(10, score),),
        }
        for candidate, score in zip(candidates, scores, strict=True)
    ]
    ranked = _rank_candidate_score_rows(
        rows,
        radii_km=(10,),
        band_tiebreaker=lambda candidate, band, aggregate: (
            -candidate.coverage,
            candidate.lake_label,
        ),
        aggregate_tiebreaker=lambda candidate, bands: (
            -candidate.coverage,
            candidate.lake_label,
        ),
        priority_before_score=True,
    )
    assert [item.candidate.lake_label for item in ranked] == ["Gamma", "Beta", "Alpha"]
    assert [item.band_scores[0].band_rank for item in ranked] == [1, 2, 3]
