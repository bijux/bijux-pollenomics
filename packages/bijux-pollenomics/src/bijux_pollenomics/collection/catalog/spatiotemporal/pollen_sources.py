"""LandClim and Neotoma spatiotemporal posture evidence."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from .model import SourceSpatiotemporalPostureRecord
from .records import (
    _available_feature_count,
    _dict,
    _document_refusals,
    _feature_has_numeric_interval,
    _geojson_features,
    _int,
    _read_document,
    _temporal_observation_posture,
)

__all__ = []


def _build_landclim_row(output_root: Path) -> SourceSpatiotemporalPostureRecord:
    root = output_root / "landclim" / "normalized"
    documents = {
        "site_sequences": _read_document(
            root / "nordic_pollen_site_sequences.geojson", geojson=True
        ),
        "temporal_grid": _read_document(
            root / "nordic_reveals_temporal_grid_cells.geojson", geojson=True
        ),
        "grid": _read_document(
            root / "nordic_reveals_grid_cells.geojson", geojson=True
        ),
    }
    payload = documents["site_sequences"].payload
    features = _geojson_features(payload)
    raw_features = payload.get("features", [])
    assert isinstance(raw_features, list)
    dispositions = Counter(
        _temporal_observation_posture(feature) for feature in raw_features
    )
    numeric_interval_count = sum(
        1 for feature in features if _feature_has_numeric_interval(feature)
    )

    refused = _document_refusals(documents)
    return SourceSpatiotemporalPostureRecord(
        source_key="landclim",
        display_name="LandClim pollen context",
        governing_surface_path="data/landclim/normalized/nordic_pollen_site_sequences.geojson",
        review_surface_paths=(
            "data/landclim/review/spatiotemporal_review.json",
            "data/landclim/normalized/landclim_summary.json",
            "data/landclim/normalized/landclim_bibliography.json",
            "data/source_family_evidence_stage_matrix.json",
        ),
        spatial_representation="site-sequence points plus time-window model polygons",
        temporal_support_posture="numeric_site_and_reveals_window_intervals",
        temporal_support_note=(
            "LandClim sequence points carry explicit temporal posture and REVEALS "
            "model cells are published as separate, filterable time-window records."
        ),
        temporal_scope="site-sequence coverage and modeled vegetation windows",
        distance_scoring_posture="supporting_pollen_context",
        distance_scoring_note=(
            "Use LandClim to strengthen pollen context around lakes; do not treat it "
            "as direct human or archaeological evidence."
        ),
        availability_status=(
            "refused"
            if documents["site_sequences"].status in {"missing", "invalid"}
            else "available_with_limitations"
            if refused or dispositions["invalid"]
            else "available"
        ),
        refusal_reasons=refused
        + (("invalid_temporal_record",) if dispositions["invalid"] else ()),
        record_count=_available_feature_count(documents["site_sequences"]),
        numeric_interval_record_count=numeric_interval_count
        if _available_feature_count(documents["site_sequences"]) is not None
        else None,
        source_document_status={name: doc.status for name, doc in documents.items()},
        source_rejected_features={
            name: doc.rejected_features for name, doc in documents.items()
        },
        temporal_dispositions=dict(sorted(dispositions.items())),
        detail_metrics={
            "site_sequence_record_count": _available_feature_count(
                documents["site_sequences"]
            ),
            "numeric_interval_record_count": numeric_interval_count
            if _available_feature_count(documents["site_sequences"]) is not None
            else None,
            "grid_cell_count": _available_feature_count(documents["grid"]),
            "temporal_grid_feature_count": _available_feature_count(
                documents["temporal_grid"]
            ),
        },
        caveats=(
            "REVEALS windows are modeled vegetation estimates, not sample-owned chronologies.",
            "Point and interval dispositions describe numeric bounds, not event precision or chronological admission.",
        ),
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
    feature_count = (
        len(_geojson_features(normalized_payload))
        if normalized.status not in {"missing", "invalid"}
        else None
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
    numeric_interval_count = _int(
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
        numeric_interval_count,
        missing_bp_count,
        without_age_count,
    )
    if review.status not in {"missing", "invalid"} and any(
        value is None for value in counts
    ):
        refused += ("invalid_or_missing_review_count",)
    if dispositions["invalid"]:
        refused += ("invalid_temporal_record",)
    if normalized.rejected_features:
        refused += ("normalized_invalid_features",)
    chronology_capture_posture = (
        str(coverage_summary.get("chronology_capture_posture", "")).strip()
        or "unresolved"
    )
    caveats = []
    if (
        chronology_capture_posture
        == "calendar_comparable_system_context_without_compact_chronology"
    ):
        caveats.append(
            "Source age-range labels include calendar-comparable BP systems, but the compact site layer withholds numeric intervals because extrema do not establish continuous site coverage."
        )
    if without_age_count is not None and without_age_count > 0:
        caveats.append(
            "Some checked-in Neotoma sites remain spatial context only because they do not carry source age-range context."
        )
    return SourceSpatiotemporalPostureRecord(
        source_key="neotoma",
        display_name="Neotoma pollen context",
        governing_surface_path="data/neotoma/normalized/nordic_pollen_sites.geojson",
        review_surface_paths=("data/neotoma/review/temporal_review.json",),
        spatial_representation="site point inventory",
        temporal_support_posture=chronology_capture_posture,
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
            "site_count_with_source_bp_labelled_context": source_bp_context_count,
            "site_count_with_calendar_comparable_bp_system_context": comparable_system_context_count,
            "site_count_with_compact_chronology_rows": chronology_count,
            "site_count_without_source_bp_labelled_context": missing_bp_count,
        },
        caveats=tuple(caveats),
    )
