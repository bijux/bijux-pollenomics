"""Neotoma posture from the projected site layer and independent review."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from .model import SourceSpatiotemporalPostureRecord
from .records import (
    _available_feature_count,
    _dict,
    _geojson_features,
    _int,
    _read_document,
    _temporal_observation_posture,
)


def _build_neotoma_row(output_root: Path) -> SourceSpatiotemporalPostureRecord:
    review = _read_document(output_root / "neotoma" / "review" / "temporal_review.json")
    normalized = _read_document(
        output_root / "neotoma" / "normalized" / "nordic_pollen_sites.geojson",
        geojson=True,
    )
    review_payload = review.payload
    normalized_payload = normalized.payload
    coverage_summary = _dict(review_payload.get("coverage_summary"))
    raw_features = normalized_payload.get("features", [])
    assert isinstance(raw_features, list)
    dispositions = Counter(
        _temporal_observation_posture(feature) for feature in raw_features
    )
    feature_count = _available_feature_count(normalized)
    numeric_interval_count = (
        dispositions["point"] + dispositions["interval"]
        if feature_count is not None
        else None
    )
    review_roster_matches = (
        feature_count is not None
        and _neotoma_review_matches_points(
            review_payload, _geojson_features(normalized_payload)
        )
    )
    source_bp_context_count = _int(
        coverage_summary.get("site_count_with_source_bp_labelled_context")
    )
    comparable_system_context_count = _int(
        coverage_summary.get("site_count_with_calendar_comparable_bp_system_context")
    )
    chronology_count = _int(
        coverage_summary.get("site_count_with_compact_chronology_rows")
    )
    review_numeric_interval_count = _int(
        coverage_summary.get("compact_numeric_site_interval_count")
    )
    missing_bp_count = _int(
        coverage_summary.get("site_count_without_source_bp_labelled_context")
    )
    without_age_count = _int(
        coverage_summary.get("site_count_without_age_range_context")
    )
    refused = tuple(
        f"{name}_{doc.status}"
        for name, doc in {"review": review, "normalized": normalized}.items()
        if doc.status in {"missing", "invalid"}
    )
    counts = (
        source_bp_context_count,
        comparable_system_context_count,
        chronology_count,
        review_numeric_interval_count,
        missing_bp_count,
        without_age_count,
    )
    if review.status not in {"missing", "invalid"} and any(
        value is None for value in counts
    ):
        refused += ("invalid_or_missing_review_count",)
    if review.status not in {"missing", "invalid"} and feature_count is not None:
        if not review_roster_matches:
            refused += ("review_site_roster_mismatch",)
        if (
            review_numeric_interval_count is not None
            and review_numeric_interval_count != numeric_interval_count
        ):
            refused += ("review_interval_count_mismatch",)
    if dispositions["invalid"]:
        refused += ("invalid_temporal_record",)
    if normalized.rejected_features:
        refused += ("normalized_invalid_features",)
    chronology_capture_posture = (
        str(coverage_summary.get("chronology_capture_posture", "")).strip()
        if review_roster_matches
        else ""
    )
    caveats = []
    if (
        chronology_capture_posture
        == "calendar_comparable_system_context_without_compact_chronology"
    ):
        caveats.append(
            "Source age-range labels include calendar-comparable BP systems, but the compact site layer withholds numeric intervals because extrema do not establish continuous site coverage."
        )
    if (
        review_roster_matches
        and without_age_count is not None
        and without_age_count > 0
    ):
        caveats.append(
            "Some checked-in Neotoma sites remain spatial context only because they do not carry source age-range context."
        )
    return SourceSpatiotemporalPostureRecord(
        source_key="neotoma",
        display_name="Neotoma pollen context",
        governing_surface_path="data/neotoma/normalized/nordic_pollen_sites.geojson",
        review_surface_paths=("data/neotoma/review/temporal_review.json",),
        spatial_representation="site point inventory",
        temporal_support_posture=chronology_capture_posture or "unresolved",
        temporal_support_note=(
            "The compact Neotoma points retain source BP-labelled context without promoting site-level extrema to numeric chronology; admitted sample-owned relational claims govern chronological comparison."
        ),
        temporal_scope="source-labelled site context with separate sample chronology",
        distance_scoring_posture="supporting_pollen_context",
        distance_scoring_note=(
            "Use Neotoma to compare pollen context around lakes; only promote it into chronology-aware support when a numeric interval is actually present."
        ),
        availability_status="refused"
        if normalized.status in {"missing", "invalid"}
        else "available_with_limitations",
        refusal_reasons=refused,
        record_count=feature_count,
        numeric_interval_record_count=numeric_interval_count,
        source_document_status={
            "review": review.status,
            "normalized": normalized.status,
        },
        temporal_dispositions=dict(sorted(dispositions.items())),
        source_rejected_features={"normalized": normalized.rejected_features},
        detail_metrics={
            "review_numeric_interval_record_count": review_numeric_interval_count,
            "site_count_with_source_bp_labelled_context": source_bp_context_count
            if review_roster_matches
            else None,
            "site_count_with_calendar_comparable_bp_system_context": comparable_system_context_count
            if review_roster_matches
            else None,
            "site_count_with_compact_chronology_rows": chronology_count
            if review_roster_matches
            else None,
            "site_count_without_source_bp_labelled_context": missing_bp_count
            if review_roster_matches
            else None,
        },
        caveats=tuple(caveats),
    )


def _neotoma_review_matches_points(
    review: dict[str, object], features: list[dict[str, object]]
) -> bool:
    """Match the governed country projection by source site ID, including multiplicity."""
    review_rows = review.get("rows")
    if (
        not isinstance(review_rows, list)
        or _int(review.get("governed_country_projected_site_count")) != len(features)
        or not all(isinstance(row, dict) for row in review_rows)
    ):
        return False
    projected_ids = [
        row.get("site_id")
        for row in review_rows
        if row.get("projection_status") == "governed_country_projection"
    ]
    point_ids = [
        _dict(feature.get("properties")).get("record_id") for feature in features
    ]
    if not all(
        isinstance(value, str) and value.strip()
        for value in (*point_ids, *projected_ids)
    ):
        return False
    point_counts = Counter(point_ids)
    return all(
        count == 1 for count in point_counts.values()
    ) and point_counts == Counter(projected_ids)
