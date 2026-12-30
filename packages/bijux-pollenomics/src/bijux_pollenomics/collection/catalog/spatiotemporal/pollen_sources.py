"""LandClim spatiotemporal posture evidence."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from .model import SourceSpatiotemporalPostureRecord
from .neotoma import _build_neotoma_row as _build_neotoma_row
from .records import (
    _available_feature_count,
    _document_refusals,
    _feature_has_numeric_interval,
    _geojson_features,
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
