"""Repository-wide evidence counts assembled from governed surfaces."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any, cast

from bijux_pollenomics.collection.sources.raa import assess_raa_density_authority
from bijux_pollenomics.governance.country_coverage.evidence.sead_decisions.publication import (
    sead_site_difference,
    sead_site_roster,
)

from .filesystem import (
    _count_files,
    _count_geojson_features,
    _count_tree_files,
    _load_json,
    _load_json_or_default,
)

__all__: list[str] = []


def _report_animal_readiness(report_root: Path) -> dict[str, int] | None:
    """Use the readiness and feature roster produced in the same report tree."""
    path = report_root / "animal_atlas_readiness.json"
    if not path.is_file():
        return None
    readiness = _load_json(path)
    if readiness.get("schema_version") != "animal-atlas-readiness.v2":
        raise ValueError("Unsupported animal atlas readiness report")
    denominators = readiness.get("reconciled_denominators")
    rows = readiness.get("rows")
    if not isinstance(denominators, dict) or not isinstance(rows, list):
        raise ValueError("Animal atlas readiness report lacks reconciled populations")

    projected: dict[str, int] = {}
    publication_counts: dict[str, int] = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Animal atlas readiness requires species rows")
        species = row.get("species_latin_name")
        if (
            not isinstance(species, str)
            or not species.strip()
            or species in publication_counts
        ):
            raise ValueError(
                "Animal atlas readiness requires distinct species identities"
            )
        published = _require_surface_count(
            _surface_count(row, "publication_candidate_count", available=True),
            "publication_candidate_count",
        )
        if published != _surface_count(row, "candidate_point_count", available=True):
            raise ValueError(
                "Animal readiness candidate counts differ within a species"
            )
        publication_counts[species] = published

    points = _load_json(report_root / "animal_point_evidence_review.json")
    point_rows = points.get("rows")
    if points.get(
        "schema_version"
    ) != "animal-point-evidence-review.v1" or not isinstance(point_rows, list):
        raise ValueError(
            "Animal point evidence review lacks a supported feature roster"
        )
    seen: set[str] = set()
    point_counts: Counter[str] = Counter()
    for point in point_rows:
        if not isinstance(point, dict):
            raise ValueError("Animal point evidence review requires feature rows")
        feature_id, species = point.get("feature_id"), point.get("species_latin_name")
        if (
            not isinstance(feature_id, str)
            or not feature_id.strip()
            or feature_id in seen
            or not isinstance(species, str)
            or species not in publication_counts
        ):
            raise ValueError(
                "Animal point evidence review has an invalid feature owner"
            )
        seen.add(feature_id)
        point_counts[species] += 1
    if _surface_count(points, "row_count", available=True) != len(seen) or any(
        point_counts[species] != count for species, count in publication_counts.items()
    ):
        raise ValueError(
            "Animal point roster and atlas readiness counts do not reconcile"
        )

    for population, field, key in (
        ("coordinate_provenance", "denominator", "coordinate_provenance_row_count"),
        ("coordinate_provenance", "mappable", "coordinate_provenance_mappable_count"),
        ("coordinate_provenance", "refused", "refused_coordinate_provenance_count"),
        ("publication", "published", "publication_candidate_count"),
        ("publication", "not_materialized", "not_materialized_count"),
        ("samples", "unresolved_subset_of_blocked", "unresolved_sample_count"),
    ):
        measures = denominators.get(population)
        if not isinstance(measures, dict):
            raise ValueError(f"Animal atlas readiness lacks {population} accounting")
        projected[key] = _require_surface_count(
            _surface_count(measures, field, available=True), field
        )
    if projected["publication_candidate_count"] != len(seen):
        raise ValueError(
            "Animal readiness publication total differs from the feature roster"
        )
    return projected


def _build_core_counts(
    data_root: Path,
    docs_root: Path,
    report_root: Path,
) -> dict[str, object]:
    paper_registry = _load_json_or_default(
        data_root / "adna" / "governance" / "source_library" / "paper_registry.json",
        {"rows": []},
    )
    reference_stash_reconciliation = _load_json_or_default(
        data_root
        / "adna"
        / "governance"
        / "source_library"
        / "reference_stash_reconciliation.json",
        {"rows": []},
    )
    reference_stash_doi_integrity = _load_json_or_default(
        data_root
        / "adna"
        / "governance"
        / "source_library"
        / "reference_stash_doi_integrity_audit.json",
        {"reference_stash_doi_count": 0},
    )
    map_readiness_path = (
        data_root / "adna" / "governance" / "cross_species_map_readiness.json"
    )
    sample_database_review_path = report_root / "animal_sample_database_review.json"
    sample_database_review = _load_json_or_default(
        sample_database_review_path,
        {"counts": {}},
    )
    collection_summary_path = data_root / "collection_summary.json"
    collection_summary_available = collection_summary_path.is_file()
    collection_summary = _load_json_or_default(collection_summary_path, {})
    landclim_summary = _load_json_or_default(
        data_root / "landclim" / "normalized" / "landclim_summary.json",
        {"site_count": 0, "grid_cell_count": 0},
    )
    neotoma_sites = _load_json_or_default(
        data_root / "neotoma" / "raw" / "neotoma_pollen_sites.json",
        {"site_count": 0},
    )
    sead_sites = _load_json_or_default(
        data_root / "sead" / "raw" / "nordic_sites.json",
        {"row_count": 0},
    )
    sead_source_bbox_count = int(cast(Any, sead_sites.get("row_count", 0)))
    sead_normalized_path = (
        data_root / "sead" / "normalized" / "nordic_environmental_sites.geojson"
    )
    sead_published_path = (
        report_root / "regions" / "nordic" / "nordic_environmental_sites.geojson"
    )
    normalized_sites = (
        sead_site_roster(_load_json(sead_normalized_path))
        if sead_normalized_path.is_file()
        else {}
    )
    sead_visible_count = len(normalized_sites)
    if sead_published_path.is_file():
        published_sites = sead_site_roster(_load_json(sead_published_path))
        difference = sead_site_difference(
            normalized_sites, published_sites, subset=False
        )
        if difference is not None:
            raise ValueError(f"Published SEAD site ownership differs: {difference}")
    if sead_visible_count > sead_source_bbox_count:
        raise ValueError("Assigned SEAD site count exceeds source bounding-box rows")
    raa_layer = _load_json_or_default(
        data_root / "raa" / "normalized" / "sweden_archaeology_layer.json",
        {"density_feature_count": 0, "counts": {}},
    )
    raa_authority = assess_raa_density_authority(data_root)

    paper_rows = list(cast(Iterable[dict[str, object]], paper_registry.get("rows", [])))
    report_readiness = _report_animal_readiness(report_root)
    totals: Mapping[str, object] = (
        report_readiness
        if report_readiness is not None
        else cast(
            Mapping[str, object],
            _load_json_or_default(map_readiness_path, {}).get("totals", {}),
        )
    )
    zero_collection_surfaces = [
        key
        for key in (
            "landclim_site_count",
            "landclim_grid_cell_count",
            "neotoma_point_count",
            "sead_point_count",
            "raa_total_site_count",
            "raa_heritage_site_count",
        )
        if collection_summary_available
        and _surface_count(collection_summary, key, available=True) == 0
    ]
    sample_counts = cast(Mapping[str, object], sample_database_review.get("counts", {}))
    map_readiness_available = (
        report_readiness is not None or map_readiness_path.is_file()
    )
    sample_database_review_available = sample_database_review_path.is_file()
    tracked_sample_count = _surface_count(
        sample_counts,
        "sample_row_count",
        available=sample_database_review_available,
    )
    mapped_sample_count = _surface_count(
        sample_counts,
        "mapped_sample_count",
        available=sample_database_review_available,
    )
    if (
        mapped_sample_count is not None
        and tracked_sample_count is not None
        and mapped_sample_count > tracked_sample_count
    ):
        raise ValueError("Animal mapped samples exceed tracked samples")
    blocked_sample_count = (
        tracked_sample_count - mapped_sample_count
        if tracked_sample_count is not None and mapped_sample_count is not None
        else None
    )
    unresolved_sample_count = _surface_count(
        totals,
        "unresolved_sample_count",
        available=map_readiness_available,
    )
    coordinate_mappable_count = _surface_count(
        totals,
        "coordinate_provenance_mappable_count",
        available=map_readiness_available,
    )
    coordinate_refused_count = _surface_count(
        totals,
        "refused_coordinate_provenance_count",
        available=map_readiness_available,
    )
    coordinate_total = _surface_count(
        totals,
        "coordinate_provenance_row_count",
        available=map_readiness_available,
    )
    coordinate_not_materialized_count = _surface_count(
        totals,
        "not_materialized_count",
        available=map_readiness_available,
    )
    publication_candidate_count = _surface_count(
        totals,
        "publication_candidate_count",
        available=map_readiness_available,
    )
    published_atlas_point_count = _surface_count(
        sample_counts,
        "published_atlas_point_count",
        available=sample_database_review_available,
    )
    if map_readiness_available:
        coordinate_mappable_count = _require_surface_count(
            coordinate_mappable_count, "coordinate_provenance_mappable_count"
        )
        coordinate_refused_count = _require_surface_count(
            coordinate_refused_count, "refused_coordinate_provenance_count"
        )
        coordinate_total = _require_surface_count(
            coordinate_total, "coordinate_provenance_row_count"
        )
        coordinate_not_materialized_count = _require_surface_count(
            coordinate_not_materialized_count, "not_materialized_count"
        )
        publication_candidate_count = _require_surface_count(
            publication_candidate_count, "publication_candidate_count"
        )
        unresolved_sample_count = _require_surface_count(
            unresolved_sample_count, "unresolved_sample_count"
        )
        if coordinate_mappable_count + coordinate_refused_count != coordinate_total:
            raise ValueError("Animal coordinate-provenance counts do not reconcile")
        if (
            publication_candidate_count + coordinate_not_materialized_count
            != coordinate_mappable_count
        ):
            raise ValueError("Animal coordinate publication counts do not reconcile")
        if (
            blocked_sample_count is not None
            and unresolved_sample_count > blocked_sample_count
        ):
            raise ValueError("Animal unresolved samples exceed blocked samples")
    if (
        sample_database_review_available
        and map_readiness_available
        and published_atlas_point_count != publication_candidate_count
    ):
        raise ValueError(
            "Animal sample publication and coordinate readiness counts do not reconcile"
        )
    return {
        "tracked_paper_count": len(paper_rows),
        "papers_with_archived_supplements": sum(
            cast(
                Iterable[int],
                (
                    1
                    for row in paper_rows
                    if int(cast(Any, row.get("supplementary_count", 0))) > 0
                ),
            )
        ),
        "published_atlas_point_count": published_atlas_point_count,
        "published_country_bundle_count": _surface_count(
            sample_counts,
            "published_country_bundle_count",
            available=sample_database_review_available,
        ),
        "reference_stash_doi_count": int(
            cast(
                Any,
                reference_stash_doi_integrity.get("reference_stash_doi_count", 0),
            )
        ),
        "tracked_aadr_release_file_count": _count_tree_files(
            data_root / "aadr" / "v66"
        ),
        "papers_with_local_reference_supplements": sum(
            1
            for row in cast(
                Iterable[dict[str, object]],
                reference_stash_reconciliation.get("rows", []),
            )
            if bool(row.get("paper_registry_present"))
            and row.get("local_reference_supplement_status") == "local_reference_staged"
        ),
        "animal_sample_database_review_available": sample_database_review_available,
        "animal_map_readiness_available": map_readiness_available,
        "animal_tracked_sample_count": tracked_sample_count,
        "animal_mapped_sample_count": mapped_sample_count,
        "animal_blocked_sample_count": blocked_sample_count,
        "animal_unresolved_sample_count": unresolved_sample_count,
        "animal_coordinate_mappable_provenance_count": coordinate_mappable_count,
        "animal_coordinate_refused_provenance_count": coordinate_refused_count,
        "animal_coordinate_provenance_count": coordinate_total,
        "animal_coordinate_not_materialized_count": coordinate_not_materialized_count,
        "tracked_landclim_site_count": int(
            cast(Any, landclim_summary.get("site_count", 0))
        ),
        "tracked_landclim_grid_cell_count": int(
            cast(Any, landclim_summary.get("grid_cell_count", 0))
        ),
        "tracked_neotoma_site_count": int(
            cast(Any, neotoma_sites.get("site_count", 0))
        ),
        "tracked_sead_site_count": sead_visible_count,
        "sead_source_bbox_site_count": sead_source_bbox_count,
        "tracked_raa_published_site_count": (
            int(
                cast(
                    Any,
                    dict(cast(Mapping[str, object], raa_layer.get("counts", {}))).get(
                        "all_published_sites", 0
                    ),
                )
            )
            if raa_authority.admitted
            else 0
        ),
        "tracked_raa_density_cell_count": (
            int(cast(Any, raa_layer.get("density_feature_count", 0)))
            if raa_authority.admitted
            else 0
        ),
        "raa_density_admitted": raa_authority.admitted,
        "raa_density_reason_codes": list(raa_authority.reason_codes),
        "tracked_boundary_feature_count": _count_geojson_features(
            data_root
            / "boundaries"
            / "normalized"
            / "nordic_country_boundaries.geojson"
        ),
        "pollen_normalized_file_count": _count_files(
            data_root / "landclim" / "normalized"
        )
        + _count_files(data_root / "neotoma" / "normalized"),
        "archaeology_normalized_file_count": _count_files(
            data_root / "sead" / "normalized"
        )
        + _count_files(data_root / "raa" / "normalized"),
        "boundary_raw_file_count": _count_files(data_root / "boundaries" / "raw"),
        "boundary_normalized_file_count": _count_files(
            data_root / "boundaries" / "normalized"
        ),
        "fieldwork_page_count": sum(
            1 for _ in (docs_root / "public" / "fieldwork").rglob("index.md")
        ),
        "source_explainer_count": sum(
            1
            for path in (docs_root / "public" / "pollenomics-data" / "sources").glob(
                "*.md"
            )
            if path.name
            not in {
                "index.md",
                "animal-source-intake.md",
            }
        ),
        "landing_page_count": sum(
            int(path.exists())
            for path in (
                docs_root / "index.md",
                docs_root / "public" / "index.md",
                docs_root / "public" / "pollenomics" / "index.md",
                docs_root / "public" / "pollenomics-data" / "index.md",
                docs_root / "internal" / "index.md",
                docs_root / "public" / "fieldwork" / "index.md",
                docs_root / "public" / "nordic-atlas" / "index.md",
            )
        ),
        "collection_summary_available": collection_summary_available,
        "zero_collection_summary_surfaces": zero_collection_surfaces,
    }


def _surface_count(
    payload: Mapping[str, object],
    field: str,
    *,
    available: bool,
) -> int | None:
    if not available:
        return None
    value = payload.get(field)
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"Repository truth {field} must be a nonnegative integer")
    return value


def _require_surface_count(value: int | None, field: str) -> int:
    if value is None:
        raise ValueError(f"Repository truth {field} is unavailable")
    return value
