from __future__ import annotations

from bijux_pollenomics.adna.domain.models.vocabularies import (
    ADNA_APPROXIMATE_COORDINATE_CONFIDENCE,
)
from bijux_pollenomics.adna.domain.source_text import (
    optional_source_text,
    required_source_text,
    source_reference,
)


def build_evidence_quality_summary(
    *,
    sample_rows: list[dict[str, object]],
    species_rows: list[dict[str, object]],
) -> dict[str, object]:
    return {
        "sample_row_count": len(sample_rows),
        "species_row_count": len(species_rows),
        **sample_evidence_counts(sample_rows),
    }


def sample_evidence_counts(rows: list[dict[str, object]]) -> dict[str, int]:
    """Count complete declared references and coordinate postures consistently."""
    return {
        "sample_lineage_backed_sample_count": sum(
            1 for row in rows if source_reference(row, "sample_lineage") is not None
        ),
        "site_evidence_backed_sample_count": sum(
            1 for row in rows if source_reference(row, "site_evidence") is not None
        ),
        "chronology_provenance_backed_sample_count": sum(
            1
            for row in rows
            if source_reference(row, "chronology_provenance") is not None
        ),
        "coordinate_provenance_backed_sample_count": sum(
            1
            for row in rows
            if source_reference(row, "coordinate_provenance") is not None
        ),
        "exact_coordinate_sample_count": sum(
            1
            for row in rows
            if (optional_source_text(row.get("coordinate_confidence")) or "") == "exact"
        ),
        "approximate_coordinate_sample_count": sum(
            1
            for row in rows
            if (optional_source_text(row.get("coordinate_confidence")) or "")
            in ADNA_APPROXIMATE_COORDINATE_CONFIDENCE
        ),
    }


def build_traceability_summary(
    *,
    sample_rows: list[dict[str, object]],
    locality_rows: list[dict[str, object]],
) -> dict[str, object]:
    return {
        "sample_record_ids": sorted(
            {
                required_source_text(row.get("sample_record_id"), "sample_record_id")
                for row in sample_rows
            }
        ),
        "site_record_ids": sorted(
            {
                required_source_text(row.get("site_record_id"), "site_record_id")
                for row in locality_rows
            }
        ),
        "sample_lineage_paths": sorted(
            {
                text
                for row in sample_rows
                if (text := optional_source_text(row.get("sample_lineage_path")))
                is not None
            }
        ),
        "site_evidence_paths": sorted(
            {
                text
                for row in locality_rows
                if (text := optional_source_text(row.get("source_artifact_path")))
                is not None
            }
        ),
        "chronology_provenance_paths": sorted(
            {
                text
                for row in sample_rows
                if (text := optional_source_text(row.get("chronology_provenance_path")))
                is not None
            }
        ),
        "coordinate_provenance_paths": sorted(
            {
                text
                for row in sample_rows
                if (text := optional_source_text(row.get("coordinate_provenance_path")))
                is not None
            }
        ),
    }


def published_chronology_value(
    value: int | None,
    precision_posture: str,
) -> int | None:
    """Publish admitted numeric chronology without hiding its caveat posture."""
    if precision_posture not in {
        "sample_precise_point",
        "sample_precise_interval",
        "sample_approximate_or_modeled",
        "contextual_interval",
    }:
        return None
    return value
