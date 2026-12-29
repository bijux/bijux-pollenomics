"""Summarize spatial and temporal context for declared fieldwork targets."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from typing import Any
from uuid import UUID

from ....adna.domain.locality import locality_sample_intervals, mapping_sample_intervals
from ....reporting.context.time import feature_time_payload
from ....reporting.map_document.temporal_admission import feature_temporal_admission
from .models import _Target as Target

TEMPORAL_JOIN_RULE = (
    "SEAD grouped features enter a window only with comparable numeric temporal "
    "semantics and spatial proximity within 20 km. Source-site UUIDs identify "
    "reported SEAD sites, not independently verified physical localities. Refused "
    "and contextual groups are counted spatially because their window is unknown. "
    "aDNA context requires numeric interval overlap."
)


def sead_accounting_fields(counts: Mapping[str, int]) -> dict[str, int]:
    """Expose source-site and temporal refusals as scalar CSV/JSON fields."""
    return {
        "sead_unresolved_site_group_count_20km": counts["unresolved_site_group_count"],
        "sead_refused_temporal_group_count_20km": counts[
            "refused_temporal_group_count"
        ],
        "sead_contextual_temporal_group_count_20km": counts[
            "contextual_temporal_group_count"
        ],
    }


def sead_temporal_exclusions(
    features: Iterable[Mapping[str, Any]],
) -> list[dict[str, object]]:
    """Keep source identities and reasons for noncomparable temporal groups."""
    excluded: list[dict[str, object]] = []
    for feature in features:
        properties = feature.get("properties")
        if not isinstance(properties, dict):
            excluded.append(
                {"record_id": None, "site_uuid": None, "status": "malformed"}
            )
            continue
        payload = feature_time_payload(properties)
        status, _ = feature_temporal_admission(payload)
        if status == "admitted":
            continue
        semantics = payload.get("temporal_semantics")
        reason = (
            semantics.get("refusal_reason_code")
            if isinstance(semantics, Mapping)
            else None
        )
        excluded.append(
            {
                "record_id": properties.get("record_id"),
                "site_uuid": properties.get("site_uuid"),
                "status": status,
                "reason": reason or None,
            }
        )
    return excluded


def qualified_geojson_context(
    *,
    target: Target,
    features: Iterable[Mapping[str, Any]],
    time_start_bp: int,
    time_end_bp: int,
    within_radius: Callable[..., bool],
    intervals_overlap: Callable[..., bool],
) -> dict[str, int]:
    """Count admitted grouped features and separately audit unsupported groups."""
    site_ids: set[str] = set()
    result = {
        "record_count": 0,
        "locality_count": 0,
        "unresolved_site_group_count": 0,
        "refused_temporal_group_count": 0,
        "contextual_temporal_group_count": 0,
    }
    for feature in features:
        geometry = feature.get("geometry", {})
        properties = feature.get("properties", {})
        if not isinstance(geometry, Mapping) or not isinstance(properties, dict):
            continue
        coordinates = geometry.get("coordinates", [])
        if (
            geometry.get("type") != "Point"
            or not isinstance(coordinates, (list, tuple))
            or len(coordinates) < 2
            or not within_radius(
                target, latitude=coordinates[1], longitude=coordinates[0]
            )
        ):
            continue
        status, interval = feature_temporal_admission(feature_time_payload(properties))
        if status == "refused":
            result["refused_temporal_group_count"] += 1
            continue
        if status != "admitted" or interval is None:
            result["contextual_temporal_group_count"] += 1
            continue
        if not intervals_overlap(time_start_bp, time_end_bp, *interval):
            continue
        result["record_count"] += 1
        site_id = properties.get("site_uuid")
        try:
            if not isinstance(site_id, str) or str(UUID(site_id)) != site_id:
                raise ValueError("Noncanonical source site UUID")
        except (ValueError, AttributeError):
            result["unresolved_site_group_count"] += 1
            continue
        site_ids.add(site_id)
    result["locality_count"] = len(site_ids)
    return result


def overlapping_geojson_context(
    *,
    target: Target,
    features: Iterable[Mapping[str, Any]],
    time_start_bp: int,
    time_end_bp: int,
    within_radius: Callable[..., bool],
    intervals_overlap: Callable[..., bool],
) -> dict[str, int]:
    """Count dated point features and locality references near the target."""
    records = []
    localities = set()
    for feature in features:
        geometry = feature.get("geometry", {})
        properties = feature.get("properties", {})
        coordinates = geometry.get("coordinates", [])
        if (
            geometry.get("type") != "Point"
            or not isinstance(coordinates, (list, tuple))
            or len(coordinates) < 2
        ):
            continue
        if not within_radius(target, latitude=coordinates[1], longitude=coordinates[0]):
            continue
        if not intervals_overlap(
            time_start_bp,
            time_end_bp,
            properties.get("time_start_bp"),
            properties.get("time_end_bp"),
        ):
            continue
        records.append(feature)
        localities.add(str(properties.get("source_url", "")))
    return {"record_count": len(records), "locality_count": len(localities)}


def overlapping_human_context(
    *,
    target: Target,
    localities: Iterable[Any],
    time_start_bp: int,
    time_end_bp: int,
    within_radius: Callable[..., bool],
    intervals_overlap: Callable[..., bool],
) -> dict[str, int]:
    """Count localities and samples with overlapping owned intervals."""
    matched_localities = 0
    matched_samples = 0
    for locality in localities:
        coordinates = locality.coordinates
        if not within_radius(
            target, latitude=coordinates.latitude, longitude=coordinates.longitude
        ):
            continue
        sample_ids = {
            sample_id
            for sample_id, interval in locality_sample_intervals(locality)
            if intervals_overlap(
                time_start_bp, time_end_bp, interval.younger_bp, interval.older_bp
            )
        }
        if sample_ids:
            matched_localities += 1
            matched_samples += len(sample_ids)
    return {"locality_count": matched_localities, "sample_count": matched_samples}


def overlapping_animal_context(
    *,
    target: Target,
    localities: Iterable[Mapping[str, Any]],
    time_start_bp: int,
    time_end_bp: int,
    within_radius: Callable[..., bool],
    intervals_overlap: Callable[..., bool],
) -> dict[str, int]:
    """Count animal localities and sample totals within the declared bounds."""
    matched_localities = 0
    matched_samples = 0
    for locality in localities:
        if not within_radius(
            target,
            latitude=locality.get("latitude"),
            longitude=locality.get("longitude"),
        ):
            continue
        sample_ids = {
            support.sample_id
            for support, interval in mapping_sample_intervals(locality)
            if intervals_overlap(
                time_start_bp, time_end_bp, interval.younger_bp, interval.older_bp
            )
        }
        if sample_ids:
            matched_localities += 1
            matched_samples += len(sample_ids)
    return {"locality_count": matched_localities, "sample_count": matched_samples}
