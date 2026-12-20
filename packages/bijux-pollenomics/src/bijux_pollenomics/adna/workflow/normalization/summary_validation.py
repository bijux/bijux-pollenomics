"""Validate caller-provided project context against the governed catalog."""

from bijux_pollenomics.adna.governance.curation import build_species_curation_manifest

from .models import AdnaProjectSummary
from .projects import _normalize_project_summaries


def validate_project_summaries(
    species_name: str, project_summaries: tuple[AdnaProjectSummary, ...]
) -> None:
    """Permit a subset of canonical project summaries without altered context."""
    curation = build_species_curation_manifest(species_name)
    canonical, _ = _normalize_project_summaries(species_name, curation.curation_class)
    by_accession = {row.project_accession: row for row in canonical}
    seen: set[str] = set()
    for row in project_summaries:
        if (
            row.project_accession in seen
            or by_accession.get(row.project_accession) != row
        ):
            raise ValueError("project summaries do not match the governed catalog")
        seen.add(row.project_accession)
