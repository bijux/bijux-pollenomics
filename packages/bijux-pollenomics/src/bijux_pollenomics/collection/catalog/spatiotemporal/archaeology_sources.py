"""SEAD and RAÄ spatiotemporal posture evidence."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from ...sources.raa import assess_raa_density_authority
from .model import SourceSpatiotemporalPostureRecord
from .records import (
    _dict,
    _geojson_features,
    _int,
    _read_document,
    _temporal_observation_posture,
)

__all__ = []


def _build_sead_row(output_root: Path) -> SourceSpatiotemporalPostureRecord:
    review = _read_document(output_root / "sead" / "review" / "temporal_review.json")
    normalized = _read_document(
        output_root / "sead" / "normalized" / "nordic_environmental_sites.geojson",
        geojson=True,
    )
    temporal = _read_document(
        output_root / "sead" / "normalized" / "nordic_temporal_evidence.geojson",
        geojson=True,
    )
    review_payload = review.payload
    inventory_summary = _dict(review_payload.get("inventory_summary"))
    feature_count = (
        len(_geojson_features(normalized.payload))
        if normalized.status not in {"missing", "invalid"}
        else None
    )
    temporal_features = _geojson_features(temporal.payload)
    raw_temporal = temporal.payload.get("features", [])
    assert isinstance(raw_temporal, list)
    dispositions = Counter(
        _temporal_observation_posture(feature) for feature in raw_temporal
    )
    temporal_feature_count = (
        sum(dispositions[status] for status in ("point", "interval"))
        if temporal.status not in {"missing", "invalid"}
        else None
    )
    record_counts = [
        _int(_dict(feature.get("properties")).get("record_count"))
        for feature in temporal_features
        if _temporal_observation_posture(feature) in {"point", "interval"}
    ]
    represented_chronology_record_count = (
        sum(value for value in record_counts if value is not None)
        if temporal_feature_count is not None
        and all(value is not None for value in record_counts)
        else None
    )
    relative_count = _int(inventory_summary.get("relative_period_row_count"))
    unresolved_count = _int(inventory_summary.get("unresolved_site_count"))
    chronology_count = _int(inventory_summary.get("chronology_record_count"))
    documents = {"review": review, "normalized": normalized, "temporal": temporal}
    refused = tuple(
        f"{name}_{doc.status}"
        for name, doc in documents.items()
        if doc.status in {"missing", "invalid"}
    )
    if review.status not in {"missing", "invalid"} and any(
        value is None for value in (relative_count, unresolved_count, chronology_count)
    ):
        refused += ("invalid_or_missing_review_count",)
    if temporal.status not in {"missing", "invalid"} and any(
        value is None for value in record_counts
    ):
        refused += ("invalid_or_missing_record_count",)
    if dispositions["invalid"]:
        refused += ("invalid_temporal_record",)
    refused += tuple(
        f"{name}_invalid_features"
        for name, doc in documents.items()
        if doc.rejected_features
    )
    temporal_capture_posture = (
        str(inventory_summary.get("temporal_capture_posture", "")).strip()
        or "unresolved"
    )
    caveats = [
        "Point and interval dispositions describe numeric bounds, not independently validated chronology."
    ]
    if temporal_capture_posture == "site_inventory_only":
        caveats.append(
            "The checked-in SEAD state is a site inventory and contextual point layer, not a repository-wide chronology-support layer."
        )
    if relative_count == 0:
        caveats.append(
            "The current Sweden-facing SEAD capture does not yet preserve linked relative-period or dating-range tables in checked-in raw form."
        )
    return SourceSpatiotemporalPostureRecord(
        source_key="sead",
        display_name="SEAD archaeology context",
        governing_surface_path="data/sead/normalized/nordic_environmental_sites.geojson",
        review_surface_paths=(
            "data/sead/review/temporal_review.json",
            "data/sead/review/evidence_legibility_review.json",
            "data/sead/review/access_model.json",
        ),
        spatial_representation="site inventory plus record-level chronology points",
        temporal_support_posture=temporal_capture_posture,
        temporal_support_note=(
            "The optional four-country SEAD site inventory is spatial context, never BP-filtered by its site envelopes. The separate Swedish discovery layer filters only eligible linked record intervals and withholds unresolved features in narrowed windows."
        ),
        temporal_scope="linked archaeology chronology",
        distance_scoring_posture="contextual_archaeology_only",
        distance_scoring_note=(
            "Use SEAD to measure archaeology context around lakes; only an eligible linked source-record interval can support a same-period comparison, never a site envelope."
        ),
        availability_status="refused"
        if normalized.status in {"missing", "invalid"}
        else "available_with_limitations",
        refusal_reasons=refused,
        record_count=feature_count,
        numeric_interval_record_count=temporal_feature_count,
        source_document_status={name: doc.status for name, doc in documents.items()},
        source_rejected_features={
            name: doc.rejected_features for name, doc in documents.items()
        },
        temporal_dispositions=dict(sorted(dispositions.items())),
        detail_metrics={
            "unresolved_site_count": unresolved_count,
            "captured_chronology_record_count": chronology_count,
            "mapped_temporal_feature_count": temporal_feature_count,
            "mapped_chronology_record_count": represented_chronology_record_count,
        },
        caveats=tuple(caveats),
    )


def _build_raa_row(output_root: Path) -> SourceSpatiotemporalPostureRecord:
    document = _read_document(
        output_root / "raa" / "normalized" / "sweden_archaeology_layer.json"
    )
    counts = _dict(document.payload.get("counts"))
    authority = assess_raa_density_authority(output_root)
    all_published_sites = (
        _int(counts.get("all_published_sites", 0)) if authority.admitted else None
    )
    return SourceSpatiotemporalPostureRecord(
        source_key="raa",
        display_name="RAÄ archaeology context",
        governing_surface_path="data/raa/normalized/sweden_archaeology_layer.json",
        review_surface_paths=("data/source_family_evidence_stage_matrix.json",),
        spatial_representation="coarse archaeology density surface",
        temporal_support_posture=(
            "spatial_density_without_time"
            if authority.admitted
            else "refused_missing_authority"
        ),
        temporal_support_note=(
            "RAÄ density has no repository-owned time windows and is admitted only "
            "when raw inventory, summary, normalized counts, and qualified review "
            "reconcile."
        ),
        temporal_scope="sweden archaeology density context",
        distance_scoring_posture=(
            "coarse_archaeology_context_only"
            if authority.admitted
            else "refused_missing_authority"
        ),
        distance_scoring_note=(
            "Use RAÄ only after authority admission and only as coarse context, "
            "never as exact site-by-site time alignment."
        ),
        availability_status="available" if authority.admitted else "refused",
        source_document_status={"normalized": document.status},
        refusal_reasons=authority.reason_codes,
        record_count=all_published_sites,
        numeric_interval_record_count=0 if authority.admitted else None,
        detail_metrics={
            "all_published_sites": all_published_sites,
            "fornlamning_count": (
                _int(counts.get("fornlamning", 0)) if authority.admitted else None
            ),
        },
        caveats=(
            (
                "The normalized density surface is excluded until its source inventory, "
                "counts, and qualified review reconcile."
            ),
        ),
    )
