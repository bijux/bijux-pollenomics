"""Refusal policy for source-owned animal sample chronology context."""

from __future__ import annotations

from collections.abc import Mapping

MAPPABLE_POSTURE = "mappable_point"
REFUSAL_ORDER = (
    "sequencing_experiment_identity",
    "sample_identity_not_final",
    "source_chronology_not_comparable",
    "source_coordinate_not_mappable",
    "sample_provenance_unavailable",
    "chronology_provenance_unavailable",
    "site_provenance_unavailable",
)

_SAMPLE_PROVENANCE_FIELDS = (
    "sample_lineage_path",
    "sample_lineage_locator",
    "sample_lineage_excerpt",
)
_CHRONOLOGY_PROVENANCE_FIELDS = (
    "chronology_provenance_path",
    "chronology_provenance_kind",
    "chronology_provenance_locator",
    "chronology_provenance_text",
)
_SITE_PROVENANCE_FIELDS = (
    "location_evidence_artifact_path",
    "location_evidence_artifact_kind",
    "location_evidence_locator",
    "location_evidence_text",
)


def refusal_reason(
    master: Mapping[str, object],
    chronology: Mapping[str, object],
    site: Mapping[str, object],
) -> str | None:
    """Return the first unsupported source condition in the governed order."""
    if master.get("sample_identity_resolution") != "final":
        return "sample_identity_not_final"
    if chronology.get("chronology_normalization_status") not in {
        "normalized_interval",
        "normalized_point",
    }:
        return "source_chronology_not_comparable"
    if site.get("coordinate_mapping_posture") != MAPPABLE_POSTURE:
        return "source_coordinate_not_mappable"
    if not _has_text(master, _SAMPLE_PROVENANCE_FIELDS):
        return "sample_provenance_unavailable"
    if not _has_text(chronology, _CHRONOLOGY_PROVENANCE_FIELDS):
        return "chronology_provenance_unavailable"
    if not _has_text(site, _SITE_PROVENANCE_FIELDS):
        return "site_provenance_unavailable"
    return None


def _has_text(row: Mapping[str, object], fields: tuple[str, ...]) -> bool:
    return all(
        isinstance(row.get(field), str) and str(row[field]).strip() for field in fields
    )
