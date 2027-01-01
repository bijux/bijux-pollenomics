"""Source loading and authority context for evidence-richness reports."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from bijux_pollenomics.collection.contracts.models import ContextPointRecord
from bijux_pollenomics.collection.sources.raa.authority import (
    capture_raa_authority_snapshot,
)

from ..inputs import (
    _load_sweden_context_points,
    _load_sweden_density_cells,
    _load_sweden_neotoma_position_notes,
    _load_sweden_pollen_points,
)
from ..methodology import _build_context_temporal_coverage_summary
from ..models import _DensityCell, _PointEvidence
from ..temporal import _extract_animal_points, _extract_human_points

__all__: list[str] = []


@dataclass(frozen=True)
class _ReportContext:
    pollen_points: tuple[ContextPointRecord, ...]
    neotoma_position_notes: dict[str, str]
    human_points: tuple[_PointEvidence, ...]
    animal_points: tuple[_PointEvidence, ...]
    sead_points: tuple[ContextPointRecord, ...]
    raa_cells: tuple[_DensityCell, ...]
    raa_authority: dict[str, object]
    source_temporal_coverage: dict[str, object]
    pollen_coordinate_review: dict[str, object]
    animal_sample_ownership_refusals: list[dict[str, object]]


def _load_report_context(
    *,
    context_root: Path,
    human_localities: Iterable[object],
    animal_localities: Iterable[dict[str, object]],
) -> _ReportContext:
    pollen_refusals: Counter[str] = Counter()
    pollen_inventory: Counter[str] = Counter()
    pollen_digests: list[str] = []
    pollen_points = _load_sweden_pollen_points(
        context_root,
        coordinate_refusals=pollen_refusals,
        source_inventory=pollen_inventory,
        source_digests=pollen_digests,
    )
    sead_points = _load_sweden_context_points(
        context_root / "sead" / "normalized" / "nordic_environmental_sites.geojson",
        country="Sweden",
    )
    source_temporal_coverage = _build_context_temporal_coverage_summary(
        pollen_points,
        context_root=context_root,
        sead_points=sead_points,
    )
    raa_snapshot = capture_raa_authority_snapshot(context_root)
    raa_authority = raa_snapshot.decision
    if raa_authority.admitted and raa_snapshot.density_bytes is None:
        raise ValueError("Admitted RAÄ density snapshot is missing source bytes")
    raa_cells = (
        _load_sweden_density_cells(
            context_root / "raa" / "normalized" / "sweden_archaeology_density.geojson",
            source_bytes=raa_snapshot.density_bytes,
        )
        if raa_authority.admitted
        else ()
    )
    animal_sample_ownership_refusals: list[dict[str, object]] = []
    animal_points = _extract_animal_points(
        animal_localities, ownership_refusals=animal_sample_ownership_refusals
    )
    return _ReportContext(
        pollen_points=pollen_points,
        neotoma_position_notes=_load_sweden_neotoma_position_notes(context_root),
        human_points=_extract_human_points(human_localities),
        animal_points=animal_points,
        animal_sample_ownership_refusals=animal_sample_ownership_refusals,
        sead_points=sead_points,
        raa_cells=raa_cells,
        raa_authority={
            "admitted": raa_authority.admitted,
            "reason_codes": list(raa_authority.reason_codes),
            "archived_feature_count": raa_authority.archived_feature_count,
            "heritage_site_count": raa_authority.heritage_site_count,
            "density_site_count": raa_authority.density_site_count,
            "density_feature_count": raa_authority.density_feature_count,
            "reviewer_id": raa_authority.reviewer_id,
        },
        source_temporal_coverage=source_temporal_coverage,
        pollen_coordinate_review={
            "source_sha256": pollen_digests,
            "accepted_point_count": len(pollen_points),
            "refusal_counts": dict(sorted(pollen_refusals.items())),
            "source_inventory_counts": dict(sorted(pollen_inventory.items())),
            "longitude_policy": "source_wgs84_without_implicit_wrapping",
            "literal_custody": "unchanged_source_bytes_identified_by_sha256",
        },
    )
