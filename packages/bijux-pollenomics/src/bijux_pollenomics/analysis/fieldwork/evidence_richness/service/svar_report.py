"""SVAR-authoritative candidate report construction."""

from __future__ import annotations

from collections import Counter
import hashlib
from pathlib import Path

from ...svar_ownership import (
    SvarOwner,
    count_conflicting_locations,
    reconcile_svar_owners,
)
from ..candidates import _derive_svar_lake_candidates
from ..candidates.matching import _registry_pollen_match_role
from ..candidates.pollen_ownership import qualify_pollen_lake_owners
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
    with svar_lake_path.open("rb") as stream:
        source_digest = hashlib.file_digest(stream, "sha256").hexdigest()
    coordinate_refusals: Counter[str] = Counter()
    source_lakes = _load_sweden_svar_lakes(
        svar_lake_path, include_unnamed=True, coordinate_refusals=coordinate_refusals
    )
    with svar_lake_path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != source_digest:
            raise ValueError("SVAR source changed during fieldwork admission")
    postures = reconcile_svar_owners(
        tuple(
            SvarOwner(lake.lake_registry_id, lake.lake_registry_uuid)
            for lake in source_lakes
        )
    )
    owner_review: dict[str, object] = dict(sorted(Counter(postures).items()))
    owner_review["conflicting_location_id_count"] = count_conflicting_locations(
        [
            (lake.lake_registry_id, lake.latitude, lake.longitude)
            for lake in source_lakes
        ]
    )
    svar_lakes = tuple(
        lake
        for lake, posture in zip(source_lakes, postures, strict=True)
        if posture == "registry_id"
        and lake.name_key
        and lake.lake_name_status not in {"fallback_waterwebb_label", "unnamed"}
    )
    quarantined = tuple(
        lake
        for lake, posture in zip(source_lakes, postures, strict=True)
        if posture != "registry_id"
        or not lake.name_key
        or lake.lake_name_status in {"fallback_waterwebb_label", "unnamed"}
    )
    owner_review["withheld_owner_count"] = len(quarantined)
    owner_review["source_coordinate_refusal_counts"] = {
        reason: count
        for reason, count in sorted(coordinate_refusals.items())
        if reason != "source_owner_unavailable"
    }
    owner_review["source_owner_unavailable_count"] = coordinate_refusals[
        "source_owner_unavailable"
    ]
    admitted_pollen = tuple(
        point
        for point in context.pollen_points
        if not coordinate_refusals
        and not any(
            _registry_pollen_match_role(lake, point) is not None for lake in quarantined
        )
    )
    owner_review["withheld_pollen_point_count"] = len(context.pollen_points) - len(
        admitted_pollen
    )
    if not svar_lakes or not context.human_points:
        report = _build_empty_report(
            radii_km,
            candidate_source="svar_lake_registry",
            source_temporal_coverage=context.source_temporal_coverage,
            raa_authority=context.raa_authority,
        )
        report.methodology["source_owner_review"] = owner_review
        report.methodology["source_registry_sha256"] = source_digest
        return report
    candidates = _derive_svar_lake_candidates(
        svar_lakes,
        pollen_points=admitted_pollen,
        neotoma_position_notes=context.neotoma_position_notes,
        human_points=context.human_points,
    )
    candidates = _attach_temporal_context(
        candidates,
        pollen_points=admitted_pollen,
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
        report.methodology["source_registry_sha256"] = source_digest
        return report
    pollen_lake_owners, ownership_counts = qualify_pollen_lake_owners(
        svar_lakes, admitted_pollen
    )
    owner_review["pollen_lake_ownership"] = ownership_counts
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
        pollen_points=admitted_pollen,
        pollen_lake_owners=pollen_lake_owners,
    )
    assessments = _rank_candidate_score_rows(
        rows,
        radii_km=radii_km,
        band_tiebreaker=_svar_band_tiebreaker,
        aggregate_tiebreaker=_svar_aggregate_tiebreaker,
        priority_before_score=True,
    )
    methodology = _build_methodology(
        radii_km,
        candidate_source="svar_lake_registry",
        source_temporal_coverage=context.source_temporal_coverage,
        candidates=candidates,
        raa_authority=context.raa_authority,
    )
    methodology["source_owner_review"] = owner_review
    methodology["source_registry_sha256"] = source_digest
    return LakeEvidenceRichnessReport(
        schema_version="sweden-lake-evidence-richness.v3",
        country="Sweden",
        radii_km=radii_km,
        candidate_count=len(assessments),
        methodology=methodology,
        assessments=assessments,
    )
