"""Profile sensitivity and grouped-context ranking behavior."""

from __future__ import annotations

from collections.abc import Iterable
import csv
from dataclasses import asdict, replace
import json
from pathlib import Path

import pytest

from bijux_pollenomics.adna import AdnaLocalitySummary
import bijux_pollenomics.analysis.fieldwork.ranking as ranking_module
from bijux_pollenomics.analysis.fieldwork.ranking import (
    CandidateSensitivityRow,
    build_ranking_sensitivity_report,
    rank_localities,
)
from bijux_pollenomics.analysis.propagation.candidates import (
    CandidateSiteContext,
    CandidateSiteScore,
)
from bijux_pollenomics.analysis.review.fieldwork.candidate_site_packets import (
    build_candidate_sites_json_payload,
    write_candidate_sites_csv,
)
from bijux_pollenomics.collection.contracts.models import ContextPointRecord

from .ranking_examples import _locality, _point


def test_sensitivity_report_shows_profile_rank_shifts() -> None:
    report = build_ranking_sensitivity_report(
        (
            _locality("Lake One", 59.0, 18.0, sample_count=3),
            _locality("Lake Two", 61.0, 15.0, sample_count=2),
        ),
        (
            _point("a", 59.01, 18.02, layer_key="neotoma-sites"),
            _point(
                "b",
                61.01,
                15.02,
                layer_key="sead-sites",
                time_start_bp=None,
                time_end_bp=None,
            ),
        ),
        radius_km=20.0,
    )

    assert report.schema_version == "candidate-site-sensitivity.v1"
    assert report.rows
    assert "fieldwork_triage" in report.rows[0].profile_ranks


def test_sensitivity_report_preserves_exact_profile_output() -> None:
    report = build_ranking_sensitivity_report(
        (
            _locality("Lake One", 59.0, 18.0, sample_count=3),
            _locality("Lake Two", 61.0, 15.0, sample_count=2),
        ),
        (
            _point("a", 59.01, 18.02, layer_key="neotoma-sites"),
            _point(
                "b",
                61.01,
                15.02,
                layer_key="sead-sites",
                time_start_bp=None,
                time_end_bp=None,
            ),
        ),
        radius_km=20.0,
    )

    assert report.as_dict() == {
        "schema_version": "candidate-site-sensitivity.v1",
        "baseline_profile": "atlas_exploration",
        "compared_profiles": [
            "atlas_exploration",
            "chronology_first",
            "context_first",
            "fieldwork_triage",
        ],
        "rows": [
            {
                "locality": "Lake One",
                "locality_token": "lake-one-59.0-18.0",
                "locality_namespace": "shared_locality",
                "locality_group_key": [
                    "token",
                    "shared_locality",
                    "lake-one-59.0-18.0",
                ],
                "baseline_profile": "atlas_exploration",
                "baseline_rank": 1,
                "profile_ranks": {
                    "atlas_exploration": 1,
                    "chronology_first": 1,
                    "context_first": 1,
                    "fieldwork_triage": 1,
                },
                "profile_statuses": {
                    "atlas_exploration": "ranked",
                    "chronology_first": "ranked",
                    "context_first": "ranked",
                    "fieldwork_triage": "ranked",
                },
                "max_rank_shift": 0,
                "recommendation_ready_profiles": [],
            },
            {
                "locality": "Lake Two",
                "locality_token": "lake-two-61.0-15.0",
                "locality_namespace": "shared_locality",
                "locality_group_key": [
                    "token",
                    "shared_locality",
                    "lake-two-61.0-15.0",
                ],
                "baseline_profile": "atlas_exploration",
                "baseline_rank": 2,
                "profile_ranks": {
                    "atlas_exploration": 2,
                    "chronology_first": 2,
                    "context_first": 2,
                    "fieldwork_triage": 2,
                },
                "profile_statuses": {
                    "atlas_exploration": "downgraded",
                    "chronology_first": "downgraded",
                    "context_first": "downgraded",
                    "fieldwork_triage": "downgraded",
                },
                "max_rank_shift": 0,
                "recommendation_ready_profiles": [],
            },
        ],
    }


def test_sensitivity_builds_each_grouped_context_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original = ranking_module.build_candidate_context
    calls = 0

    def counted_build_candidate_context(
        locality: AdnaLocalitySummary,
        context_points: Iterable[ContextPointRecord],
        *,
        co_located_localities: Iterable[AdnaLocalitySummary] | None = None,
        radius_km: float = 25.0,
    ) -> CandidateSiteContext:
        nonlocal calls
        calls += 1
        return original(
            locality,
            context_points,
            co_located_localities=co_located_localities,
            radius_km=radius_km,
        )

    monkeypatch.setattr(
        ranking_module, "build_candidate_context", counted_build_candidate_context
    )

    report = build_ranking_sensitivity_report(
        (
            _locality("Lake One", 59.0, 18.0, token="shared:lake-one"),
            _locality(
                "Lake One",
                59.0,
                18.0,
                token="shared:lake-one",
                species_latin_name="Equus caballus",
                species_common_name="horse",
            ),
            _locality("Lake Two", 61.0, 15.0),
        ),
        (_point("context", 59.01, 18.02),),
    )

    assert report.compared_profiles == (
        "atlas_exploration",
        "chronology_first",
        "context_first",
        "fieldwork_triage",
    )
    assert calls == 2


def test_namespaced_tokens_stay_distinct_in_every_profile() -> None:
    first = _locality("First", 58.0, 19.0, token="17", sample_count=3)
    second = _locality("Second", 62.0, 15.0, token="17", sample_count=1)
    second = replace(second, identity=replace(second.identity, namespace="other"))
    report = build_ranking_sensitivity_report((first, second), ())
    assert len(report.rows) == 2
    by_namespace = {row.locality_namespace: row for row in report.rows}
    assert set(by_namespace) == {"shared_locality", "other"}
    for profile in report.compared_profiles:
        assert {row.profile_ranks[profile] for row in report.rows} == {1, 2}


def test_existing_candidate_constructors_accept_omitted_identity_extensions() -> None:
    locality = _locality("Lake", 59.0, 18.0)
    score = rank_localities((locality,), ())[0]
    row = build_ranking_sensitivity_report((locality,), ()).rows[0]
    for instance, constructor in (
        (score, CandidateSiteScore),
        (row, CandidateSensitivityRow),
    ):
        values = asdict(instance)
        values.pop("locality_namespace")
        values.pop("locality_group_key")
        reconstructed = constructor(**values)
        assert reconstructed.locality_namespace == ""
        assert reconstructed.locality_group_key == ()


def test_shared_anchor_refuses_incompatible_coordinates() -> None:
    first = _locality("First", 58.0, 19.0, token="17")
    second = _locality("Second", 62.0, 15.0, token="17")
    with pytest.raises(ValueError, match="Conflicting coordinates"):
        build_ranking_sensitivity_report((first, second), ())


def test_shared_anchor_uses_a_complete_source_coordinate_pair() -> None:
    complete = _locality("Lake", 59.0, 18.0, token="shared", sample_count=1)
    incomplete = replace(
        _locality("Lake", 59.0, 18.0, token="shared", sample_count=3),
        sample_namespace="separate:archive",
        coordinates=replace(complete.coordinates, latitude=None),
    )
    point = _point("context", 59.01, 18.02)
    for rows in ((complete, incomplete), (incomplete, complete)):
        assert rank_localities(rows, (point,))[0].nearby_context_points == 1


def test_partial_coordinate_rows_do_not_invent_a_complete_anchor() -> None:
    complete = _locality("Lake", 59.0, 18.0, token="shared")
    latitude_only = replace(
        complete, coordinates=replace(complete.coordinates, longitude=None)
    )
    longitude_only = replace(
        complete,
        sample_namespace="separate:archive",
        coordinates=replace(complete.coordinates, latitude=None),
    )
    point = _point("context", 59.01, 18.02)
    for rows in ((latitude_only, longitude_only), (longitude_only, latitude_only)):
        assert rank_localities(rows, (point,))[0].nearby_context_points == 0


def test_tokenless_fallback_anchors_remain_distinct_in_sensitivity(
    tmp_path: Path,
) -> None:
    first = _locality("Lake", 58.0, 19.0)
    second = _locality("Lake", 62.0, 15.0)
    first = replace(first, identity=replace(first.identity, stable_token=""))
    second = replace(second, identity=replace(second.identity, stable_token=""))
    report = build_ranking_sensitivity_report((first, second), ())
    for profile in report.compared_profiles:
        assert {row.profile_ranks[profile] for row in report.rows} == {1, 2}
    expected = {row.locality_group_key for row in report.rows}
    assert len(expected) == 2
    assert all(key[:2] == ("fallback", "shared_locality") for key in expected)
    assert all(len(key) == 3 and len(key[2]) == 64 for key in expected)
    sensitivity_rows = report.as_dict()["rows"]
    assert isinstance(sensitivity_rows, list)
    assert {tuple(row["locality_group_key"]) for row in sensitivity_rows} == expected
    scores = rank_localities((first, second), ())
    ranking_rows = build_candidate_sites_json_payload(scores)["rows"]
    assert isinstance(ranking_rows, list)
    assert {tuple(row["locality_group_key"]) for row in ranking_rows} == expected
    path = tmp_path / "ranking.csv"
    write_candidate_sites_csv(path, scores)
    with path.open(encoding="utf-8", newline="") as handle:
        csv_keys = {
            tuple(json.loads(row["locality_group_key"]))
            for row in csv.DictReader(handle)
        }
    assert csv_keys == expected
