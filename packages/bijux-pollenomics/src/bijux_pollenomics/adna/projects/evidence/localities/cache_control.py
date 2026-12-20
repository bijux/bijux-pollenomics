"""Invalidate source-derived locality views after a source refresh."""


def clear_locality_evidence_caches() -> None:
    """Discard cached locality products whose source files may have changed."""
    from .completeness import (
        build_project_locality_completeness_rows,
        build_species_locality_completeness_rows,
    )
    from .conflicts import build_sample_locality_conflict_ledger
    from .curation import build_sample_locality_manual_curation_workflow_rows
    from .evidence_rows import build_project_sample_locality_evidence_rows
    from .normalization import build_site_name_normalization_dictionary_rows
    from .substitutions import build_project_locality_substitution_ledger
    from .worksheets import build_project_locality_worksheet_rows

    for builder in (
        build_project_locality_completeness_rows,
        build_species_locality_completeness_rows,
        build_sample_locality_conflict_ledger,
        build_sample_locality_manual_curation_workflow_rows,
        build_project_sample_locality_evidence_rows,
        build_site_name_normalization_dictionary_rows,
        build_project_locality_substitution_ledger,
        build_project_locality_worksheet_rows,
    ):
        builder.cache_clear()
