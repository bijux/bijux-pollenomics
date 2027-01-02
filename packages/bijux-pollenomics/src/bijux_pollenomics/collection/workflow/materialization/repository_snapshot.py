from __future__ import annotations

from collections.abc import Mapping
import json
from pathlib import Path

from ....config import DEFAULT_AADR_VERSION
from ...catalog.hashes import build_source_hashes
from ...catalog.metadata import build_repository_source_metadata
from ...catalog.provenance import build_source_provenance
from ...catalog.replacement import build_source_replacement_rules
from ...catalog.traceability import build_source_traceability_records
from ...contracts.cardinality import resolve_declared_count
from ...contracts.families.metrics import retained_coverage_counts
from ...contracts.models import DataCollectionSummary
from ..planning.layout import AVAILABLE_SOURCES, build_source_output_roots
from .contracts import (
    write_data_contract_surfaces,
    write_source_family_contract,
    write_source_family_state_matrix,
)
from .reports import (
    build_data_collection_summary,
    initialize_source_counts,
)
from .summary import write_collection_summary

__all__ = [
    "build_repository_collection_summary",
    "build_repository_source_counts",
    "materialize_repository_collection_snapshot",
    "materialize_repository_source_summary_products",
]


def build_repository_source_counts(
    output_root: Path, *, version: str = DEFAULT_AADR_VERSION
) -> dict[str, int]:
    """Reconstruct counts from the selected release and retained source products."""
    output_root = Path(output_root)
    return _source_counts(
        output_root, retained_coverage_counts(output_root, version=version)
    )


def _source_counts(
    output_root: Path, coverage_counts: Mapping[str, int | None]
) -> dict[str, int]:
    counts = initialize_source_counts()
    for key in ("aadr_file_count", "neotoma_point_count", "sead_point_count"):
        # The numeric compatibility fields use zero when qualified coverage is unavailable.
        value = coverage_counts[key]
        counts[key] = 0 if value is None else value
    landclim = _read_count_object(
        output_root / "landclim/normalized/landclim_summary.json"
    )
    for key in ("site_count", "grid_cell_count", "temporal_grid_feature_count"):
        metric = f"landclim_{key}"
        counts[metric] = resolve_declared_count(
            landclim, key, field=metric, absent_default=0
        )
    raa = _read_count_object(
        output_root / "raa/normalized/sweden_archaeology_layer.json"
    )
    raa_counts = raa.get("counts", {})
    if not isinstance(raa_counts, dict):
        raise ValueError("RAÄ counts must be an object")
    for key, metric in (
        ("all_published_sites", "raa_total_site_count"),
        ("fornlamning", "raa_heritage_site_count"),
    ):
        counts[metric] = resolve_declared_count(
            raa_counts, key, field=metric, absent_default=0
        )
    svar = _read_count_object(output_root / "svar/normalized/svar_summary.json")
    counts["svar_lake_count"] = resolve_declared_count(
        svar, "lake_count", field="svar_lake_count", absent_default=0
    )
    return counts


def _read_count_object(path: Path) -> dict[str, object]:
    if not path.is_file():
        return {}

    def unique_members(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate source count member: {key}")
            result[key] = value
        return result

    payload = json.loads(
        path.read_text(encoding="utf-8"), object_pairs_hook=unique_members
    )
    if not isinstance(payload, dict):
        raise ValueError(f"source count document must be an object: {path.name}")
    return payload


def build_repository_collection_summary(
    output_root: Path,
    *,
    version: str = DEFAULT_AADR_VERSION,
) -> DataCollectionSummary:
    """Build the checked-in collection summary from the existing repository data tree."""
    output_root = Path(output_root)
    selected_sources = AVAILABLE_SOURCES
    source_output_roots = build_source_output_roots(
        output_root=output_root, version=version
    )
    source_metadata = build_repository_source_metadata(
        selected_sources=selected_sources,
        version=version,
        source_output_roots=source_output_roots,
    )
    source_hashes = {
        source: hashes.as_receipt()
        for source, hashes in build_source_hashes(
            source_output_roots=source_output_roots,
            selected_sources=selected_sources,
        ).items()
    }
    source_provenance = build_source_provenance(
        selected_sources=selected_sources,
        source_output_roots=source_output_roots,
        source_metadata=source_metadata,
        source_hashes=source_hashes,
    )
    source_replacement_rules = build_source_replacement_rules(
        selected_sources=selected_sources,
        source_output_roots=source_output_roots,
    )
    source_traceability = build_source_traceability_records(
        selected_sources=selected_sources,
        source_metadata=source_metadata,
        source_hashes=source_hashes,
    )
    coverage_counts = retained_coverage_counts(output_root, version=version)
    return build_data_collection_summary(
        output_root=output_root,
        version=version,
        collected_sources=selected_sources,
        source_output_roots=source_output_roots,
        source_metadata=source_metadata,
        source_hashes=source_hashes,
        source_provenance=source_provenance,
        source_replacement_rules=source_replacement_rules,
        source_traceability=source_traceability,
        boundary_source="boundaries" if (output_root / "boundaries").is_dir() else None,
        counts=_source_counts(output_root, coverage_counts),
        coverage_counts=coverage_counts,
    )


def materialize_repository_collection_snapshot(
    output_root: Path,
    *,
    version: str = DEFAULT_AADR_VERSION,
) -> DataCollectionSummary:
    """Refresh the checked-in collection summary and contract surfaces in place."""
    summary = build_repository_collection_summary(output_root, version=version)
    write_data_contract_surfaces(summary)
    write_collection_summary(summary, validate_stage=True)
    return summary


def materialize_repository_source_summary_products(
    output_root: Path,
    *,
    version: str = DEFAULT_AADR_VERSION,
) -> DataCollectionSummary:
    """Refresh collection summary products without unrelated contract surfaces."""
    summary = build_repository_collection_summary(output_root, version=version)
    write_source_family_contract(summary)
    write_source_family_state_matrix(summary)
    write_collection_summary(summary, validate_stage=True)
    return summary
