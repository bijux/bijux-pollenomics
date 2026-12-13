"""Build a separately versioned, source-bound sample chronology view."""

from pathlib import Path

from bijux_pollenomics.adna.domain.chronology_epoch import source_bound_chronology_epoch

from .rows import build_project_sample_chronology_rows


def build_source_bound_chronology_view(
    output_root: Path, project_accession: str
) -> dict[str, object]:
    """Recompute one project without changing or authenticating retained products."""
    with source_bound_chronology_epoch():
        rows = [
            row.as_dict()
            for row in build_project_sample_chronology_rows(
                output_root, project_accession
            )
        ]
    if not rows:
        raise ValueError("source-bound chronology has no recovered sample rows")
    return {
        "schema_version": "animal-project-sample-chronology.v2",
        "chronology_policy": "source-bound-v2",
        "source_authentication": "not_verified",
        "source_completeness": "not_verified",
        "project_accession": project_accession,
        "row_count": len(rows),
        "rows": rows,
    }
