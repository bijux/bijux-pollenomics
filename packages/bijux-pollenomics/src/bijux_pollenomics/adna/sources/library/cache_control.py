"""Coordinated source-library cache invalidation."""

from __future__ import annotations

from .reference_stash import _reference_stash_records_cached
from .registries import (
    _build_paper_registry_cached,
    _build_project_registry_cached,
    _build_supplement_zip_member_registry_cached,
)
from .storage import _build_source_artifact_index_cached


def _clear_source_library_caches() -> None:
    from bijux_pollenomics.adna.projects.evidence.localities.cache_control import (
        clear_locality_evidence_caches,
    )
    from bijux_pollenomics.adna.projects.sample_master.tables.workbook import (
        clear_workbook_caches,
    )

    clear_locality_evidence_caches()
    clear_workbook_caches()
    _build_source_artifact_index_cached.cache_clear()
    _build_project_registry_cached.cache_clear()
    _build_paper_registry_cached.cache_clear()
    _build_supplement_zip_member_registry_cached.cache_clear()
    _reference_stash_records_cached.cache_clear()
