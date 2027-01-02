from __future__ import annotations

from dataclasses import replace
import json

from bijux_pollenomics.analysis.fieldwork.evidence_richness import (
    LakeEvidenceCandidate,
    LakeEvidenceRichnessAssessment,
    LakeEvidenceSourceAnchor,
)
from bijux_pollenomics.collection.contracts.occurrence_chronology import (
    occurrence_display_mean,
    occurrence_support_intervals,
)
from bijux_pollenomics.core.temporal_semantics import BpInterval

from ..lake_fieldwork_priority import optional_band_score
from .presentation import (
    _candidate_description,
    _candidate_media_links,
    _render_ambiguity_cell,
)


def _build_candidate_features(
    assessment: LakeEvidenceRichnessAssessment,
) -> list[dict[str, object]]:
    candidate = assessment.candidate
    temporal_sources = _candidate_temporal_sources(candidate)
    sources = temporal_sources or (None,)
    return [
        {
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [candidate.longitude, candidate.latitude],
            },
            "properties": {
                "source": "bijux-pollenomics",
                "layer_key": "lake-evidence-candidates",
                "layer_label": "Sweden lake evidence candidates",
                "category": "Lake evidence candidate",
                "country": "Sweden",
                "record_id": _temporal_record_id(candidate, source_point),
                "name": candidate.lake_label,
                "geometry_type": "Point",
                "subtitle": "Sweden lake evidence candidate",
                "description": candidate.ambiguity_note
                or _candidate_description(candidate),
                "source_url": candidate.representative_source_url,
                "record_count": 1,
                "media_links": _candidate_media_links(candidate),
                "popup_rows": [
                    *_candidate_popup_rows(assessment),
                    *_temporal_popup_rows(source_point),
                ],
                **_temporal_properties(source_point),
            },
        }
        for source_point in sources
    ]


def _candidate_popup_rows(
    assessment: LakeEvidenceRichnessAssessment,
) -> list[dict[str, str]]:
    candidate = assessment.candidate
    band_20 = optional_band_score(assessment, 20)
    unavailable = "Unavailable for requested radii"
    return [
        {"label": "Aggregate rank", "value": str(assessment.aggregate_rank)},
        {"label": "Aggregate score", "value": f"{assessment.aggregate_score:.4f}"},
        {
            "label": "Coordinates",
            "value": f"{candidate.latitude:.6f}, {candidate.longitude:.6f}",
        },
        {
            "label": "Coordinate method",
            "value": candidate.coordinate_resolution_method,
        },
        {
            "label": "Representative source",
            "value": (
                f"{candidate.representative_source_record} "
                f"({candidate.representative_source_name})"
            ),
        },
        {
            "label": "Lake registry id",
            "value": candidate.lake_registry_id or "Not available",
        },
        {
            "label": "Lake name status",
            "value": candidate.lake_name_status or "Not available",
        },
        {
            "label": "Lake area",
            "value": (
                f"{candidate.lake_area_km2:.3f} km²"
                if candidate.lake_area_km2 is not None
                else "Not available"
            ),
        },
        {
            "label": "Sampling posture",
            "value": candidate.lake_sampling_posture or "Not available",
        },
        {
            "label": "Sampling fit",
            "value": f"{candidate.lake_sampling_fit:.4f}",
        },
        {
            "label": "Sampling readiness",
            "value": candidate.lake_sampling_readiness_posture,
        },
        {
            "label": "Sampling evidence still required",
            "value": ", ".join(candidate.lake_sampling_missing_inputs)
            or "Not recorded",
        },
        {
            "label": "Pollen sources",
            "value": ", ".join(candidate.pollen_sources) or "None",
        },
        {
            "label": "Direct pollen with numeric chronology",
            "value": str(candidate.time_aware_direct_pollen_records),
        },
        {
            "label": "20 km pollen context records with numeric chronology",
            "value": str(band_20.time_aware_pollen_record_count)
            if band_20 is not None
            and band_20.time_aware_pollen_record_count is not None
            else unavailable,
        },
        {
            "label": "20 km pollen lake candidates with numeric chronology",
            "value": str(band_20.time_aware_pollen_lake_count)
            if band_20 is not None and band_20.time_aware_pollen_lake_count is not None
            else unavailable,
        },
        {
            "label": "20 km pollen context records overlapping nearby human chronology",
            "value": str(band_20.human_overlap_pollen_record_count)
            if band_20 is not None
            and band_20.human_overlap_pollen_record_count is not None
            else unavailable,
        },
        {
            "label": "20 km pollen lake candidates overlapping nearby human chronology",
            "value": str(band_20.human_overlap_pollen_lake_count)
            if band_20 is not None
            and band_20.human_overlap_pollen_lake_count is not None
            else unavailable,
        },
        {
            "label": "20 km SEAD with numeric chronology",
            "value": str(band_20.time_aware_sead_site_count)
            if band_20 is not None
            else unavailable,
        },
        {
            "label": "20 km SEAD overlapping nearby human chronology",
            "value": str(band_20.human_overlap_sead_site_count)
            if band_20 is not None
            else unavailable,
        },
        {
            "label": "Duplicate Sweden names",
            "value": str(candidate.duplicate_name_count),
        },
        {
            "label": "Coordinate spread",
            "value": f"{candidate.coordinate_spread_km:.2f} km",
        },
        {
            "label": "Identity diagnostics",
            "value": _render_ambiguity_cell(candidate.ambiguity_flags),
        },
        {
            "label": "Identity note",
            "value": candidate.ambiguity_note or "No explicit identity warning.",
        },
    ]


def _candidate_temporal_sources(
    candidate: LakeEvidenceCandidate,
) -> tuple[LakeEvidenceSourceAnchor, ...]:
    if candidate.temporal_context_points:
        return candidate.temporal_context_points
    return _candidate_direct_temporal_sources(candidate)


def _candidate_direct_temporal_sources(
    candidate: LakeEvidenceCandidate,
) -> tuple[LakeEvidenceSourceAnchor, ...]:
    projected: list[LakeEvidenceSourceAnchor] = []
    for anchor in candidate.supporting_source_points:
        intervals = occurrence_support_intervals(
            source_layer_key=anchor.source_layer_key,
            temporal_semantics=anchor.temporal_semantics,
            time_start_bp=anchor.time_start_bp,
            time_end_bp=anchor.time_end_bp,
            occurrence_supports=anchor.occurrence_supports,
        )
        projected.extend(
            _project_direct_interval(anchor, interval, multiple=len(intervals) > 1)
            for interval in intervals
        )
    return tuple(projected)


def _project_direct_interval(
    anchor: LakeEvidenceSourceAnchor, interval: BpInterval, *, multiple: bool
) -> LakeEvidenceSourceAnchor:
    start, end = int(interval.younger_bp), int(interval.older_bp)
    if anchor.occurrence_supports is None:
        mean = occurrence_display_mean(
            anchor.time_mean_bp, interval, anchor.temporal_semantics
        )
        semantics = anchor.temporal_semantics
        if mean is None:
            semantics = {
                **(semantics or {}),
                "time_mean_bp": None,
                "mean_display_posture": "unavailable",
            }
            if anchor.time_mean_bp is not None:
                note = "The source point mean is not admitted for display."
                prior = semantics.get("comparison_note")
                semantics["comparison_note"] = (
                    f"{prior} {note}" if isinstance(prior, str) and prior else note
                )
    else:
        mean = None
        # Expose admitted bounds while keeping native member IDs with the source.
        semantics = {
            "comparability_posture": "numeric_interval_with_caveat",
            "evidence_class": "source_owned_occurrence_bounds",
            "chronology_role": "direct_occurrence_support",
            "time_start_bp": start,
            "time_end_bp": end,
            "time_mean_bp": None,
            "mean_display_posture": "unavailable",
            "comparison_note": "These bounds describe one admitted source occurrence.",
        }
    return replace(
        anchor,
        time_start_bp=start,
        time_end_bp=end,
        time_mean_bp=mean,
        time_label=f"{start}–{end} BP" if start != end else f"{start} BP",
        temporal_semantics=semantics,
        temporal_component_key=f"calendar-bp:{start}:{end}" if multiple else "",
    )


def _render_temporal_evidence_json(candidate: LakeEvidenceCandidate) -> str:
    return json.dumps(
        [
            source_point.as_dict()
            for source_point in _candidate_direct_temporal_sources(candidate)
        ],
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    )


def _render_context_evidence_json(candidate: LakeEvidenceCandidate) -> str:
    return json.dumps(
        [source_point.as_dict() for source_point in candidate.temporal_context_points],
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    )


def _temporal_record_id(
    candidate: LakeEvidenceCandidate,
    source_point: LakeEvidenceSourceAnchor | None,
) -> str:
    if source_point is None:
        return candidate.lake_token
    record = f"{candidate.lake_token}:{source_point.source_record}"
    if source_point.temporal_component_key:
        record = f"{record}:{source_point.temporal_component_key}"
    return record


def _temporal_properties(
    source_point: LakeEvidenceSourceAnchor | None,
) -> dict[str, object]:
    if source_point is None:
        return {
            "time_start_bp": None,
            "time_end_bp": None,
            "time_mean_bp": None,
            "time_label": "Chronology unresolved",
            "temporal_semantics": {
                "comparability_posture": "unresolved",
                "comparison_note": (
                    "The lake identity remains visible, but no numeric direct or "
                    "nearby contextual interval supports time filtering."
                ),
            },
        }
    return {
        "time_start_bp": source_point.time_start_bp,
        "time_end_bp": source_point.time_end_bp,
        "time_mean_bp": source_point.time_mean_bp,
        "time_label": source_point.time_label,
        "temporal_semantics": source_point.temporal_semantics or {},
    }


def _temporal_popup_rows(
    source_point: LakeEvidenceSourceAnchor | None,
) -> list[dict[str, str]]:
    if source_point is None:
        return [{"label": "Temporal support", "value": "No numeric temporal context"}]
    interval_label = source_point.time_label or (
        f"{source_point.time_start_bp}–{source_point.time_end_bp} BP"
    )
    return [
        {
            "label": "Temporal support",
            "value": (
                f"{interval_label} ({source_point.evidence_role.replace('_', ' ')})"
            ),
        },
        {"label": "Temporal source", "value": source_point.source_record},
        {
            "label": "Context records",
            "value": str(source_point.record_count),
        },
        {
            "label": "Context radius",
            "value": (
                f"{source_point.context_radius_km} km"
                if source_point.context_radius_km is not None
                else "Direct lake evidence"
            ),
        },
    ]
