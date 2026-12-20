"""Opt-in in-memory animal locality chronology under source-bound policy."""

from __future__ import annotations

from pathlib import Path

from bijux_pollenomics.adna.domain.chronology_epoch import source_bound_chronology_epoch

from .cache_control import clear_normalization_source_caches
from .localities import _build_species_project_locality_records
from .models import AdnaProjectSummary
from .samples import _build_sample_records
from .summary_validation import validate_project_summaries


def build_source_bound_locality_view(
    species_name: str,
    project_summaries: tuple[AdnaProjectSummary, ...],
    *,
    output_root: Path | None = None,
) -> dict[str, object]:
    """Build localities and their sample support together under the v2 policy.

    This view is not a published artifact and does not authenticate source
    acquisition or completeness. Sample records are regenerated inside the
    same policy scope so an earlier v1 build cannot silently supply their dates.
    Project summaries must be a nonduplicated subset of the governed catalog.
    Sources must remain stable during a build; this is not an atomic snapshot.
    """
    validate_project_summaries(species_name, project_summaries)
    clear_normalization_source_caches()
    with source_bound_chronology_epoch():
        samples, sample_refusals = _build_sample_records(
            species_name, project_summaries, output_root=output_root
        )
        localities, locality_refusals = _build_species_project_locality_records(
            species_name,
            project_summaries,
            sample_records=samples,
            output_root=output_root,
        )
        locality_rows = [row.as_dict() for row in localities]
        sample_refusal_rows = [row.as_dict() for row in sample_refusals]
        locality_refusal_rows = [row.as_dict() for row in locality_refusals]
    return {
        "schema_version": "animal-source-bound-locality-view.v1",
        "chronology_policy": "source-bound-v2",
        "source_authentication": "not_verified",
        "source_completeness": "not_verified",
        "publication_status": "not_published",
        "localities": locality_rows,
        "sample_refusals": sample_refusal_rows,
        "locality_refusals": locality_refusal_rows,
    }
