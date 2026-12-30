"""Unit-safe repository-truth count contracts."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, cast

import pytest

from bijux_pollenomics.governance.repository_truth.metrics.claims import (
    _build_claim_freeze_reasons,
)
from bijux_pollenomics.governance.repository_truth.metrics.counts import (
    _build_core_counts,
    _require_surface_count,
    _surface_count,
)
from bijux_pollenomics.governance.repository_truth.metrics.filesystem import (
    _format_metric_map,
)
from bijux_pollenomics.governance.repository_truth.sources.acquisition import (
    build_repository_source_acquisition_queue,
)
from bijux_pollenomics.governance.repository_truth.sources.scientific_progress import (
    build_repository_scientific_progress_audit,
)


def test_missing_collection_summary_is_reported_as_unavailable(tmp_path: Path) -> None:
    data, docs, report = tmp_path / "data", tmp_path / "docs", tmp_path / "report"
    counts = _build_core_counts(data, docs, report)
    assert counts["collection_summary_available"] is False
    assert counts["zero_collection_summary_surfaces"] == []
    assert "collection summary is unavailable" in _build_claim_freeze_reasons(counts)
    queue = build_repository_source_acquisition_queue(
        data_root=data, docs_root=docs, report_root=report
    )
    assert any(
        row["current_gap"] == "collection summary is unavailable"
        for row in cast(Any, queue["rows"])
    )
    progress = build_repository_scientific_progress_audit(
        data_root=data, docs_root=docs, report_root=report
    )
    assert "collection summary is unavailable" in cast(Any, progress["findings"])


def test_valid_collection_summary_retains_zero_reporting(tmp_path: Path) -> None:
    data, docs, report = tmp_path / "data", tmp_path / "docs", tmp_path / "report"
    data.mkdir()
    summary = {
        "landclim_site_count": 1,
        "landclim_grid_cell_count": 2,
        "neotoma_point_count": 0,
        "sead_point_count": 4,
        "raa_total_site_count": 5,
        "raa_heritage_site_count": 6,
    }
    (data / "collection_summary.json").write_text(json.dumps(summary))
    counts = _build_core_counts(data, docs, report)
    assert counts["collection_summary_available"] is True
    assert counts["zero_collection_summary_surfaces"] == ["neotoma_point_count"]
    assert (
        "collection summary reports zero counts that need source reconciliation"
        in _build_claim_freeze_reasons(counts)
    )
    queue = build_repository_source_acquisition_queue(
        data_root=data, docs_root=docs, report_root=report
    )
    row = next(
        row
        for row in cast(Any, queue["rows"])
        if row["queue_key"] == "neotoma_point_count_collection_summary_repair"
    )
    assert (
        row["current_gap"] == "collection summary reports `neotoma_point_count` as zero"
    )
    assert row["required_outcome"] == (
        "compare the summary count with source evidence before deciding whether it needs correction"
    )
    progress = build_repository_scientific_progress_audit(
        data_root=data, docs_root=docs, report_root=report
    )
    assert (
        "collection_summary still reports zero counts for neotoma_point_count"
        in cast(Any, progress["findings"])
    )


@pytest.mark.parametrize("value", [None, False, "0", -1])
def test_invalid_collection_summary_counts_are_refused(
    tmp_path: Path, value: object
) -> None:
    data = tmp_path / "data"
    data.mkdir()
    (data / "collection_summary.json").write_text(
        json.dumps({"landclim_site_count": value})
    )
    with pytest.raises(ValueError, match="landclim_site_count.*nonnegative integer"):
        _build_core_counts(data, tmp_path / "docs", tmp_path / "report")


def test_incomplete_collection_summary_is_refused(tmp_path: Path) -> None:
    data = tmp_path / "data"
    data.mkdir()
    (data / "collection_summary.json").write_text(
        json.dumps({"landclim_site_count": 1})
    )
    with pytest.raises(
        ValueError, match="landclim_grid_cell_count.*nonnegative integer"
    ):
        _build_core_counts(data, tmp_path / "docs", tmp_path / "report")


def test_available_surface_counts_fail_closed() -> None:
    assert _surface_count({"count": 7}, "count", available=True) == 7
    assert _surface_count({}, "count", available=False) is None

    for value in (None, "", "7", -1, False):
        with pytest.raises(ValueError, match="nonnegative integer"):
            _surface_count({"count": value}, "count", available=True)


def test_required_surface_count_fails_closed_when_unavailable() -> None:
    assert _require_surface_count(7, "count") == 7
    with pytest.raises(ValueError, match="Repository truth count is unavailable"):
        _require_surface_count(None, "count")


def test_metric_rendering_names_unavailable_values() -> None:
    assert _format_metric_map({"count": None, "available": False}) == (
        "`count` unavailable, `available` false"
    )


def _write_animal_accounting(
    root: Path,
    *,
    tracked: int = 10,
    mapped: int = 6,
    published: int = 3,
    unresolved: int = 4,
    mappable_coordinates: int = 5,
    refused_coordinates: int = 2,
    coordinate_total: int = 7,
    publication_candidates: int = 3,
    not_materialized: int = 2,
) -> tuple[Path, Path, Path]:
    data_root = root / "data"
    docs_root = root / "docs"
    report_root = docs_root / "report"
    readiness_path = (
        data_root / "adna" / "governance" / "cross_species_map_readiness.json"
    )
    readiness_path.parent.mkdir(parents=True)
    report_root.mkdir(parents=True)
    readiness_path.write_text(
        json.dumps(
            {
                "totals": {
                    "unresolved_sample_count": unresolved,
                    "coordinate_provenance_mappable_count": mappable_coordinates,
                    "refused_coordinate_provenance_count": refused_coordinates,
                    "coordinate_provenance_row_count": coordinate_total,
                    "publication_candidate_count": publication_candidates,
                    "not_materialized_count": not_materialized,
                }
            }
        ),
        encoding="utf-8",
    )
    (report_root / "animal_sample_database_review.json").write_text(
        json.dumps(
            {
                "counts": {
                    "sample_row_count": tracked,
                    "mapped_sample_count": mapped,
                    "published_atlas_point_count": published,
                    "published_country_bundle_count": 4,
                }
            }
        ),
        encoding="utf-8",
    )
    return data_root, docs_root, report_root


def test_animal_accounting_keeps_units_separate_and_reconciled(tmp_path: Path) -> None:
    roots = _write_animal_accounting(tmp_path)

    counts = _build_core_counts(*roots)

    assert counts["animal_tracked_sample_count"] == 10
    assert counts["animal_mapped_sample_count"] == 6
    assert counts["animal_blocked_sample_count"] == 4
    assert counts["animal_unresolved_sample_count"] == 4
    assert counts["animal_coordinate_provenance_count"] == 7
    assert counts["animal_coordinate_mappable_provenance_count"] == 5
    assert counts["animal_coordinate_refused_provenance_count"] == 2
    assert counts["published_atlas_point_count"] == 3


@pytest.mark.parametrize(
    "overrides",
    [
        {"coordinate_total": 8},
        {"not_materialized": 1},
        {"publication_candidates": 4, "not_materialized": 1},
        {"unresolved": 5},
        {"published": 2},
        {"mapped": 11},
    ],
)
def test_animal_accounting_refuses_cross_surface_drift(
    tmp_path: Path,
    overrides: dict[str, int],
) -> None:
    roots = _write_animal_accounting(tmp_path, **overrides)

    with pytest.raises(ValueError, match="Animal"):
        _build_core_counts(*roots)


@pytest.mark.parametrize(
    "change", ["none", "wrong_species", "duplicate_feature", "wrong_total"]
)
def test_report_accounting_uses_same_generation_feature_roster(
    tmp_path: Path, change: str
) -> None:
    roots = _write_animal_accounting(tmp_path, published=4)
    report_root = roots[2]
    readiness = {
        "schema_version": "animal-atlas-readiness.v2",
        "reconciled_denominators": {
            "samples": {"unresolved_subset_of_blocked": 4},
            "coordinate_provenance": {"denominator": 8, "mappable": 6, "refused": 2},
            "publication": {
                "published": 3 if change == "wrong_total" else 4,
                "not_materialized": 2,
            },
        },
        "rows": [
            {
                "species_latin_name": species,
                "publication_candidate_count": count,
                "candidate_point_count": count,
            }
            for species, count in (("Equus caballus", 3), ("Capra hircus", 1))
        ],
    }
    features = [
        {"feature_id": str(i), "species_latin_name": species}
        for i, species in enumerate(["Equus caballus"] * 3 + ["Capra hircus"])
    ]
    if change == "wrong_species":
        features[0]["species_latin_name"] = "Capra hircus"
    if change == "duplicate_feature":
        features[1]["feature_id"] = features[0]["feature_id"]
    (report_root / "animal_atlas_readiness.json").write_text(json.dumps(readiness))
    (report_root / "animal_point_evidence_review.json").write_text(
        json.dumps(
            {
                "schema_version": "animal-point-evidence-review.v1",
                "row_count": 4,
                "rows": features,
            }
        )
    )
    if change != "none":
        with pytest.raises(ValueError, match="Animal"):
            _build_core_counts(*roots)
    else:
        counts = _build_core_counts(*roots)
        assert counts["published_atlas_point_count"] == 4
        assert counts["animal_coordinate_provenance_count"] == 8
        assert counts["animal_coordinate_mappable_provenance_count"] == 6


def test_missing_animal_accounting_remains_unavailable(tmp_path: Path) -> None:
    counts = _build_core_counts(
        tmp_path / "data",
        tmp_path / "docs",
        tmp_path / "docs" / "report",
    )

    assert counts["animal_sample_database_review_available"] is False
    assert counts["animal_map_readiness_available"] is False
    assert counts["animal_tracked_sample_count"] is None
    assert counts["animal_coordinate_provenance_count"] is None
