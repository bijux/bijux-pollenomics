"""Preserve source posture qualifications in fieldwork methodology reports."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path

from bijux_pollenomics.collection.catalog.spatiotemporal.records import (
    PostureDocument,
    posture_record_refusals,
    read_posture_count,
    read_posture_document,
)


def _merge_source_temporal_review(
    summary: dict[str, object], document: PostureDocument, *, source_family: str
) -> None:
    if source_family not in {"neotoma", "sead"}:
        raise ValueError("Unsupported temporal review source family")
    section, posture, fields = (
        (
            "coverage_summary",
            "chronology_capture_posture",
            {
                "source_bp_labelled_context_record_count": "site_count_with_source_bp_labelled_context",
                "calendar_comparable_bp_system_context_record_count": "site_count_with_calendar_comparable_bp_system_context",
                "compact_chronology_row_record_count": "site_count_with_compact_chronology_rows",
            },
        )
        if source_family == "neotoma"
        else (
            "inventory_summary",
            "temporal_capture_posture",
            {"site_inventory_only_record_count": "site_inventory_only_row_count"},
        )
    )
    summary["temporal_review_document_status"] = document.status
    values = document.payload.get(section)
    records = values if isinstance(values, dict) else {}
    reasons = []
    if document.status in {"missing", "invalid"}:
        reasons.append(f"temporal_review_{document.status}")
    elif values is not None and not isinstance(values, dict):
        reasons.append("temporal_review_section_invalid")
    capture = records.get(posture)
    if isinstance(capture, str) and capture.strip():
        summary["capture_posture"] = capture.strip()
    statuses = {}
    for destination, source in fields.items():
        raw = records.get(source)
        count = read_posture_count(raw)
        summary[destination] = count
        status = (
            "available"
            if count is not None
            else "unavailable"
            if raw is None
            else "invalid"
        )
        statuses[destination] = status
        if status != "available":
            reasons.append(f"{source}_{status}")
    summary["temporal_review_count_status"] = statuses
    summary["temporal_review_refusal_reasons"] = reasons


def _load_source_spatiotemporal_posture_lookup(
    path: Path,
) -> tuple[dict[str, dict[str, object]], str]:
    document = read_posture_document(path)
    if document.status in {"missing", "invalid", "empty"}:
        return {}, document.status
    rows = document.payload.get("rows")
    if not isinstance(rows, list):
        return {}, "invalid"
    lookup: dict[str, dict[str, object]] = {}
    for row in rows:
        if not isinstance(row, dict):
            return {}, "invalid"
        key = row.get("source_key")
        if (
            not isinstance(key, str)
            or not key.strip()
            or key != key.strip()
            or key in lookup
        ):
            return {}, "invalid"
        lookup[key] = row
    return lookup, "available" if rows else "empty"


def _merge_source_spatiotemporal_posture(
    summary: dict[str, object],
    payload: dict[str, object] | None,
    *,
    source_family: str,
    document_status: str = "available",
) -> None:
    if not isinstance(payload, dict):
        summary["source_posture"] = {
            "availability_status": "unavailable",
            "source_document_status": {"registry": document_status},
            "refusal_reasons": [
                f"registry_{document_status}"
                if document_status != "available"
                else "source_posture_row_missing"
            ],
        }
        if source_family == "landclim":
            summary["capture_posture"] = "source_posture_unavailable"
        return
    invalid = posture_record_refusals(payload)
    if invalid:
        summary["source_posture"] = {
            "availability_status": "refused",
            "source_document_status": {"registry_row": "invalid"},
            "refusal_reasons": list(invalid),
            "scope": "governing_source_surface_not_filtered_context_records",
        }
        if source_family == "landclim":
            summary["capture_posture"] = "source_posture_refused"
        return
    for field in (
        "spatial_representation",
        "temporal_support_posture",
        "temporal_support_note",
        "temporal_scope",
        "distance_scoring_posture",
        "distance_scoring_note",
    ):
        value = payload.get(field)
        if isinstance(value, str) and value.strip():
            summary[field] = value.strip()
    detail_metrics = payload.get("detail_metrics")
    if isinstance(detail_metrics, dict):
        summary["detail_metrics"] = deepcopy(detail_metrics)
    caveats = payload.get("caveats")
    if isinstance(caveats, (list, tuple)):
        summary["caveats"] = [
            item.strip() for item in caveats if isinstance(item, str) and item.strip()
        ]
    fields = (
        "availability_status",
        "refusal_reasons",
        "source_document_status",
        "temporal_dispositions",
        "source_rejected_features",
        "record_count",
        "numeric_interval_record_count",
        "detail_metrics",
    )
    posture = {field: deepcopy(payload[field]) for field in fields if field in payload}
    reasons = posture.get("refusal_reasons")
    if isinstance(reasons, tuple):
        posture["refusal_reasons"] = list(reasons)
    posture["scope"] = "governing_source_surface_not_filtered_context_records"
    posture.setdefault("availability_status", "unavailable")
    posture.setdefault("refusal_reasons", ["legacy_posture_status_unavailable"])
    summary["source_posture"] = posture
    if source_family == "landclim":
        summary["capture_posture"] = "source_temporal_dispositions"
