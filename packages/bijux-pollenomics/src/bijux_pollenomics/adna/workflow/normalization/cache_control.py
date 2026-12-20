"""Refresh source-derived caches at normalization entry boundaries."""


def clear_normalization_source_caches() -> None:
    """Discard decoded workbooks and locality views before reading source data."""
    from bijux_pollenomics.adna.projects.evidence.localities.cache_control import (
        clear_locality_evidence_caches,
    )
    from bijux_pollenomics.adna.projects.sample_master.tables.workbook import (
        clear_workbook_caches,
    )

    clear_locality_evidence_caches()
    clear_workbook_caches()
