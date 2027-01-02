"""Evidence-richness methodology and coverage reporting."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
from pathlib import Path

from bijux_pollenomics.collection.catalog.spatiotemporal.records import (
    read_posture_document,
)
from bijux_pollenomics.collection.contracts.models import ContextPointRecord
from bijux_pollenomics.collection.contracts.occurrence_chronology import (
    occurrence_support_interval,
)
from bijux_pollenomics.core.temporal_semantics import (
    InvalidBpIntervalError,
    canonical_bp_interval,
    normalize_temporal_semantics_payload,
    temporal_semantics_has_numeric_interval,
)

from .models import (
    _COORDINATE_SPREAD_FLAG_KM,
    _LAKE_MATCH_DISTANCE_KM,
    _REGISTRY_NAME_CONTEXT_DISTANCE_KM,
    LakeEvidenceCandidate,
    LakeEvidenceRichnessReport,
)
from .score_policy import score_policy
from .source_posture import (
    _load_source_spatiotemporal_posture_lookup,
    _merge_source_spatiotemporal_posture,
    _merge_source_temporal_review,
)
from .temporal import (
    _context_point_has_numeric_interval,
)

__all__ = []

_SOURCE_POSITION_NOTE_RULE = (
    "Neotoma source anchors preserve the reported site note verbatim. Recognised "
    "position warnings also appear in the candidate's identity-review note. "
    "Unclassified site notes remain available for review and do not establish "
    "coordinate certainty."
)


def _build_empty_report(
    radii_km: tuple[int, ...],
    *,
    candidate_source: str = "pollen_candidate_points",
    source_temporal_coverage: dict[str, object] | None = None,
    raa_authority: dict[str, object] | None = None,
) -> LakeEvidenceRichnessReport:
    return LakeEvidenceRichnessReport(
        schema_version="sweden-lake-evidence-richness.v3",
        country="Sweden",
        radii_km=radii_km,
        methodology=_build_methodology(
            radii_km,
            candidate_source=candidate_source,
            source_temporal_coverage=source_temporal_coverage,
            raa_authority=raa_authority,
        ),
        candidate_count=0,
        assessments=(),
    )


def _build_methodology(
    radii_km: tuple[int, ...],
    *,
    candidate_source: str = "pollen_candidate_points",
    source_temporal_coverage: dict[str, object] | None = None,
    candidates: Sequence[LakeEvidenceCandidate] = (),
    raa_authority: dict[str, object] | None = None,
) -> dict[str, object]:
    raa_admitted = raa_authority is not None and raa_authority.get("admitted") is True
    if candidate_source in {
        "svar_registry_authority_unavailable",
        "svar_registry_invalid",
    }:
        registry_invalid = candidate_source == "svar_registry_invalid"
        payload: dict[str, object] = {
            "candidate_derivation": (
                "No SVAR lake candidates were admitted because the governing "
                "normalized registry is invalid."
                if registry_invalid
                else "No SVAR lake candidates were admitted because the derived review "
                "subset exists without its governing normalized registry."
            ),
            "candidate_source": candidate_source,
            "availability_status": "blocked",
            "refusal_reason": (
                "governing_svar_registry_invalid"
                if registry_invalid
                else "governing_svar_registry_missing"
            ),
            "governing_surface": ("data/svar/normalized/sweden_lake_registry.geojson"),
            "derived_subset_admitted": False,
            "distance_bands": list(radii_km),
            "temporal_navigation": _temporal_navigation_summary(candidates),
        }
        if source_temporal_coverage:
            payload["source_temporal_coverage"] = source_temporal_coverage
        if raa_authority is not None:
            payload["raa_density_authority"] = raa_authority
        return payload
    policy = score_policy(candidate_source)
    score_declaration = {
        "candidate_source": policy.candidate_source,
        "distance_bands": list(radii_km),
        "aggregate_radius_weights": {
            str(radius): weight
            for radius, weight in policy.weights_at(radii_km).items()
        },
        "score_components": dict(policy.components),
    }
    if candidate_source == "svar_lake_registry":
        payload = {
            "candidate_derivation": (
                "Candidates come from the Sweden lake registry published through "
                "SMHI SVAR. Each candidate uses a declared registry point or "
                "an interior point derived from a qualified water polygon. "
                "Only lakes with at least one human aDNA locality within 50 km "
                "remain in the ranked set. Registry names that clearly describe "
                "engineered water bodies or wetlands instead of sampling lakes are "
                "kept out of the shortlist."
            ),
            **score_declaration,
            "ranking_decision_rule": (
                "Aggregate and band ranks sort first by human aDNA locality and "
                "sample coverage, then by direct pollen support, then by broader "
                "pollen and archaeology context, with sampling fit and blended score "
                "used as later tie-breakers."
            ),
            "pollen_counting_rule": (
                "Nearby pollen lake counts use distinct SVAR IDs with unique direct-proximity matches, "
                "exclude the candidate lake itself and omit unmatched or ambiguous ownership; "
                "record and distinct owner counts are reported separately for dated and "
                "human-overlapping pollen. A record is a projected pollen context point, "
                "identified by source, record ID and coordinates; it may represent multiple "
                "underlying datasets or windows. The existing "
                "score uses the legacy record-based "
                "chronology and overlap fields; reporting the distinct lake counts does not "
                "change its weights. Direct and nearby pollen form one evidence family."
            ),
            "temporal_alignment_rule": (
                "Neotoma pollen and SEAD archaeology remain lake-anchored context "
                "layers, but their stronger chronology contribution comes only from "
                "records with numeric BP intervals that overlap nearby human locality "
                "windows."
            ),
            "identity_diagnostics": {
                "source_position_note_rule": _SOURCE_POSITION_NOTE_RULE,
                "coordinate_spread_flag_km": _COORDINATE_SPREAD_FLAG_KM,
                "pollen_proximity_limit_km": _LAKE_MATCH_DISTANCE_KM,
                "pollen_name_context_limit_km": _REGISTRY_NAME_CONTEXT_DISTANCE_KM,
                "coordinate_resolution_methods": [
                    "svar_source_point",
                    "svar_polygon_representative_point",
                ],
                "ambiguity_flags": [
                    "duplicate_sweden_name",
                    "non_official_registry_name",
                    "source_position_note",
                ],
            },
            "pollen_note": (
                f"Direct pollen proximity is the great-circle distance of at most {_LAKE_MATCH_DISTANCE_KM:g} km "
                "between the recorded pollen point and the SVAR display anchor. It "
                "supports discovery and leaves physical basin and core identity unresolved. "
                "The nearby pollen signal then adds "
                "broader pollen context within the active distance band, with extra "
                "credit when those pollen records carry comparable chronology that "
                "overlaps nearby human localities."
            ),
            "sampling_note": (
                "Lake suitability remains separate from evidence density. Very small "
                "basins stay visible but score lower, while registry names that "
                "clearly point to wetlands, pits, ponds, or engineered water bodies "
                "do not enter the ranked shortlist."
            ),
            "archaeology_note": (
                "SEAD contributes site-level point counts and gains stronger weight "
                "when those site spans are numerically comparable and overlap nearby "
                "human locality windows. RAÄ contributes coarse density cells, so the "
                "archaeology term still measures surrounding evidence richness rather "
                "than exact site-to-lake proximity."
                if raa_admitted
                else "SEAD contributes site-level point counts and gains stronger "
                "weight when those site spans are numerically comparable and overlap "
                "nearby human locality windows. RAÄ density is excluded because its "
                "source authority is refused; the SEAD terms are renormalized."
            ),
            "animal_note": (
                "Domesticated animal aDNA remains a secondary contextual signal. "
                "Human aDNA is the decisive ranking term, direct pollen is the "
                "next tie-break, and archaeology resolves ties among similarly "
                "sampled lakes."
            ),
        }
        if source_temporal_coverage:
            payload["source_temporal_coverage"] = source_temporal_coverage
        if raa_authority is not None:
            payload["raa_density_authority"] = raa_authority
        payload["temporal_navigation"] = _temporal_navigation_summary(candidates)
        return payload
    payload = {
        "candidate_derivation": (
            "Candidates come from Sweden-scoped Neotoma and LandClim pollen "
            "points whose names or site descriptions identify lake-like basins. "
            f"Same-name records are joined by links of at most {_LAKE_MATCH_DISTANCE_KM:g} km. "
            "A chain can span a greater distance, and the candidate records that span. "
            "The most frequent source coordinate is chosen at six decimal places; ties "
            "favour the smallest total distance to the source records. This records "
            "a display anchor without establishing lake or core identity."
        ),
        **score_declaration,
        "pollen_counting_rule": (
            "Nearby record counts refer to projected pollen context records associated with "
            "neighboring lake candidates. Lake counts refer to those candidates, "
            "not independently qualified SVAR water bodies. The existing score "
            "uses candidate counts for chronology and human overlap. A context record "
            "is a projected source, record ID and coordinate and can represent multiple "
            "datasets or windows; the separately "
            "reported record counts do not change its weights."
        ),
        "identity_diagnostics": {
            "source_position_note_rule": _SOURCE_POSITION_NOTE_RULE,
            "coordinate_spread_flag_km": _COORDINATE_SPREAD_FLAG_KM,
            "name_match_distance_km": _LAKE_MATCH_DISTANCE_KM,
            "coordinate_resolution_methods": [
                "shared_source_coordinate",
                "modal_source_coordinate_with_distance_tiebreak",
            ],
            "ambiguity_flags": [
                "duplicate_sweden_name",
                "source_coordinate_spread",
                "source_name_variants",
                "source_position_note",
                "linked_coordinates_span_beyond_match_distance",
            ],
        },
        "archaeology_note": (
            "SEAD contributes site-level point counts. RAÄ contributes coarse "
            "1-degree density cells, so the RAÄ term captures archaeology "
            "richness around the lake rather than precise site-by-site distance."
            if raa_admitted
            else "SEAD contributes site-level point counts. RAÄ density is excluded "
            "because its source authority is refused; the SEAD terms are "
            "renormalized."
        ),
        "animal_note": (
            "Domesticated animal aDNA remains sparse in the current Sweden bundle. "
            "The ranking keeps that sparsity visible instead of inflating it."
        ),
    }
    if source_temporal_coverage:
        payload["source_temporal_coverage"] = source_temporal_coverage
    if raa_authority is not None:
        payload["raa_density_authority"] = raa_authority
    payload["temporal_navigation"] = _temporal_navigation_summary(candidates)
    return payload


def _temporal_navigation_summary(
    candidates: Sequence[LakeEvidenceCandidate],
) -> dict[str, object]:
    source_layer_counts = Counter(
        point.source_layer_key
        for candidate in candidates
        for point in candidate.temporal_context_points
    )
    window_counts = Counter(
        str(
            normalize_temporal_semantics_payload(point.temporal_semantics).get(
                "temporal_window_key", "unresolved"
            )
        )
        for candidate in candidates
        for point in candidate.temporal_context_points
    )
    return {
        "candidate_count": len(candidates),
        "candidate_with_numeric_context_count": sum(
            1
            for candidate in candidates
            if any(
                temporal_semantics_has_numeric_interval(
                    normalize_temporal_semantics_payload(point.temporal_semantics)
                )
                for point in candidate.temporal_context_points
            )
        ),
        "candidate_with_direct_numeric_pollen_count": sum(
            1
            for candidate in candidates
            if any(
                occurrence_support_interval(
                    source_layer_key=point.source_layer_key,
                    temporal_semantics=point.temporal_semantics,
                    time_start_bp=point.time_start_bp,
                    time_end_bp=point.time_end_bp,
                )
                is not None
                for point in candidate.supporting_source_points
            )
        ),
        "context_summary_count": sum(
            len(candidate.temporal_context_points) for candidate in candidates
        ),
        "context_source_layer_counts": dict(sorted(source_layer_counts.items())),
        "context_window_counts": dict(sorted(window_counts.items())),
        "context_radius_km": 50,
        "interpretation_rule": (
            "Temporal context summaries support time navigation for the ranked lake "
            "set. They remain explicitly separate from direct lake pollen chronology."
        ),
    }


def _build_context_temporal_coverage_summary(
    pollen_points: Sequence[ContextPointRecord],
    *,
    context_root: Path,
    sead_points: Sequence[ContextPointRecord],
) -> dict[str, object]:
    posture_lookup, posture_status = _load_source_spatiotemporal_posture_lookup(
        context_root / "source_spatiotemporal_posture_registry.json"
    )
    neotoma_summary = _temporal_coverage_summary(
        point
        for point in pollen_points
        if point.layer_key == "neotoma-pollen" or point.source == "Neotoma"
    )
    landclim_summary = _temporal_coverage_summary(
        point
        for point in pollen_points
        if point.layer_key == "landclim-sites" or point.source == "LandClim"
    )
    sead_summary = _temporal_coverage_summary(sead_points)
    _merge_source_temporal_review(
        neotoma_summary,
        read_posture_document(
            context_root / "neotoma" / "review" / "temporal_review.json"
        ),
        source_family="neotoma",
    )
    _merge_source_temporal_review(
        sead_summary,
        read_posture_document(
            context_root / "sead" / "review" / "temporal_review.json"
        ),
        source_family="sead",
    )
    _merge_source_spatiotemporal_posture(
        neotoma_summary,
        posture_lookup.get("neotoma"),
        source_family="neotoma",
        document_status=posture_status,
    )
    _merge_source_spatiotemporal_posture(
        landclim_summary,
        posture_lookup.get("landclim"),
        source_family="landclim",
        document_status=posture_status,
    )
    _merge_source_spatiotemporal_posture(
        sead_summary,
        posture_lookup.get("sead"),
        source_family="sead",
        document_status=posture_status,
    )
    if not landclim_summary.get("capture_posture"):
        landclim_summary["capture_posture"] = "spatial_inventory_only"
    return {
        "neotoma_pollen": neotoma_summary,
        "landclim_pollen": landclim_summary,
        "sead_archaeology": sead_summary,
    }


def _temporal_coverage_summary(
    points: Iterable[ContextPointRecord],
) -> dict[str, object]:
    materialized_points = tuple(points)
    total_records = len(materialized_points)
    numeric_interval_records = sum(
        1 for point in materialized_points if _context_point_has_numeric_interval(point)
    )
    site_span_records = sum(1 for point in materialized_points if _has_site_span(point))
    return {
        "record_count": total_records,
        # Retain the current legacy field meaning; older reports may count spans.
        "numeric_interval_record_count": numeric_interval_records,
        "numeric_interval_share": round(numeric_interval_records / total_records, 4)
        if total_records
        else 0.0,
        "occurrence_support_record_count": numeric_interval_records,
        "site_span_record_count": site_span_records,
        "count_semantics": "site-spans-and-occurrence-support.v1",
        "legacy_numeric_interval_meaning": (
            "In this producer numeric_interval_record_count counts records with "
            "admitted occurrence support; historical reports may count site spans."
        ),
    }


def _has_site_span(point: ContextPointRecord) -> bool:
    """Count declared site coverage without treating the span as an occurrence."""
    semantics = point.temporal_semantics
    if not isinstance(semantics, dict) or semantics.get("precision_posture") not in {
        "site_sequence_interval",
        "site_interval",
        "site_interval_with_uncertainty",
        "site_interval_with_context",
        "site_extrema_without_continuity",
    }:
        return False
    if not temporal_semantics_has_numeric_interval(semantics) or (
        semantics.get("time_start_bp") != point.time_start_bp
        or semantics.get("time_end_bp") != point.time_end_bp
    ):
        return False
    try:
        return canonical_bp_interval(point.time_start_bp, point.time_end_bp) is not None
    except InvalidBpIntervalError:
        return False
