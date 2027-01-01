"""Controls for the declared human-first SVAR ordering."""

from dataclasses import dataclass
from types import SimpleNamespace

import pytest

from bijux_pollenomics.analysis.fieldwork.evidence_richness.service.ranking import (
    _build_candidate_score_rows,
    _rank_candidate_score_rows,
)


@dataclass(frozen=True)
class Band:
    radius_km: int
    total_score: float
    band_rank: int = 0


def test_human_coverage_precedes_score_and_score_breaks_support_ties() -> None:
    candidates = [
        SimpleNamespace(lake_label="Alpha", lake_token="alpha", coverage=9),
        SimpleNamespace(lake_label="Beta", lake_token="beta", coverage=10),
        SimpleNamespace(lake_label="Gamma", lake_token="gamma", coverage=10),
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


def test_same_name_ties_are_ranked_by_owner_after_scientific_priority() -> None:
    def rank(tokens: list[str], scores: dict[str, float]) -> dict[str, tuple[int, int]]:
        rows = [
            {
                "candidate": SimpleNamespace(
                    lake_label="Shared", lake_token=token, coverage=10
                ),
                "aggregate_score": scores[token],
                "band_scores": (Band(10, scores[token]),),
            }
            for token in tokens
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
        return {
            item.candidate.lake_token: (
                item.aggregate_rank,
                item.band_scores[0].band_rank,
            )
            for item in ranked
        }

    assert (
        rank(["b", "a"], {"a": 0.5, "b": 0.5})
        == rank(["a", "b"], {"a": 0.5, "b": 0.5})
        == {"a": (1, 1), "b": (2, 2)}
    )
    assert rank(["a", "b"], {"a": 0.4, "b": 0.5}) == {"b": (1, 1), "a": (2, 2)}


def test_duplicate_lake_owners_remain_refused_before_ranking() -> None:
    candidates = [
        SimpleNamespace(lake_token="same"),
        SimpleNamespace(lake_token="same"),
    ]
    with pytest.raises(ValueError, match="owner tokens are duplicated"):
        _build_candidate_score_rows(
            candidates=candidates,
            radii_km=(10,),
            human_points=(),
            animal_points=(),
            sead_points=(),
            raa_cells=(),
            raa_density_admitted=False,
            aggregate_radius_weights={10: 1.0},
            total_score_policy=lambda candidate, signals: 0.0,
        )
