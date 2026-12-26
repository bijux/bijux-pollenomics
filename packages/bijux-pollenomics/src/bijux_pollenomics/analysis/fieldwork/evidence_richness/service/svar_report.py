"""SVAR-authoritative candidate report construction."""

from __future__ import annotations

from pathlib import Path

from ...svar_ownership import SvarOwner, reconcile_svar_owners
from ..candidates import _derive_svar_lake_candidates
from ..inputs import _load_sweden_svar_lakes
from ..methodology import _build_empty_report, _build_methodology
from ..models import _SVAR_AGGREGATE_RADIUS_WEIGHTS, LakeEvidenceRichnessReport
from ..temporal import _attach_temporal_context
from .context import _ReportContext
from .policies import (
    _svar_aggregate_tiebreaker,
    _svar_band_tiebreaker,
    _svar_total_score,
)
from .ranking import _build_candidate_score_rows, _rank_candidate_score_rows

__all__: list[str] = []


def _build_svar_lake_report(
    *,
    radii_km: tuple[int, ...],
    svar_lake_path: Path,
    context: _ReportContext,
) -> LakeEvidenceRichnessReport:
    source_lakes = _load_sweden_svar_lakes(svar_lake_path)
    postures = reconcile_svar_owners(
        tuple(
            SvarOwner(lake.lake_registry_id, lake.lake_registry_uuid)
            for lake in source_lakes
        )
    )
    owner_review = [
        {
            "registry_id": lake.lake_registry_id,
            "registry_uuid": lake.lake_registry_uuid,
            "name": lake.lake_name,
            "latitude": lake.latitude,
            "longitude": lake.longitude,
            "posture": posture,
        }
        for lake, posture in zip(source_lakes, postures, strict=True)
        if posture != "registry_id"
    ]
    owner_review.sort(
        key=lambda row: (
            str(row["registry_id"]),
            str(row["registry_uuid"]),
            str(row["name"]),
            str(row["latitude"]),
            str(row["longitude"]),
        )
    )
    svar_lakes = tuple(
        lake
        for lake, posture in zip(source_lakes, postures, strict=True)
        if posture in {"registry_id", "uuid_only"}
    )
    if not svar_lakes or not context.human_points:
        report = _build_empty_report(
            radii_km,
            candidate_source="svar_lake_registry",
            source_temporal_coverage=context.source_temporal_coverage,
            raa_authority=context.raa_authority,
        )
        report.methodology["source_owner_review"] = owner_review
        return report
    candidates = _derive_svar_lake_candidates(
        svar_lakes,
        pollen_points=context.pollen_points,
        neotoma_position_notes=context.neotoma_position_notes,
        human_points=context.human_points,
    )
    candidates = _attach_temporal_context(
        candidates,
        pollen_points=context.pollen_points,
        human_points=context.human_points,
        animal_points=context.animal_points,
        sead_points=context.sead_points,
    )
    if not candidates:
        report = _build_empty_report(
            radii_km,
            candidate_source="svar_lake_registry",
            source_temporal_coverage=context.source_temporal_coverage,
            raa_authority=context.raa_authority,
        )
        report.methodology["source_owner_review"] = owner_review
        return report
    rows = _build_candidate_score_rows(
        candidates=candidates,
        radii_km=radii_km,
        human_points=context.human_points,
        animal_points=context.animal_points,
        sead_points=context.sead_points,
        raa_cells=context.raa_cells,
        raa_density_admitted=context.raa_authority.get("admitted") is True,
        aggregate_radius_weights=_SVAR_AGGREGATE_RADIUS_WEIGHTS,
        total_score_policy=_svar_total_score,
        pollen_points=context.pollen_points,
    )
    assessments = _rank_candidate_score_rows(
        rows,
        radii_km=radii_km,
        band_tiebreaker=_svar_band_tiebreaker,
        aggregate_tiebreaker=_svar_aggregate_tiebreaker,
    )
    methodology = _build_methodology(
        radii_km,
        candidate_source="svar_lake_registry",
        source_temporal_coverage=context.source_temporal_coverage,
        candidates=candidates,
        raa_authority=context.raa_authority,
    )
    methodology["source_owner_review"] = owner_review
    return LakeEvidenceRichnessReport(
        schema_version="sweden-lake-evidence-richness.v3",
        country="Sweden",
        radii_km=radii_km,
        candidate_count=len(assessments),
        methodology=methodology,
        assessments=assessments,
    )
