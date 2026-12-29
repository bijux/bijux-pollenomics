"""Qualify SEAD source groups for Swedish fieldwork context."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from typing import Any
from uuid import UUID

from ....reporting.context.time import feature_time_payload
from ....reporting.map_document.temporal_admission import feature_temporal_admission
from ..source_qualification import qualify_point_geometry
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
        "sead_refused_source_group_count_20km": counts["refused_source_group_count"],
    }


def sead_excluded_groups(
    features: Iterable[Mapping[str, Any]],
) -> list[dict[str, object]]:
    """Keep identities and reasons for source or temporal group refusals."""
    excluded: list[dict[str, object]] = []
    for feature in features:
        properties = feature.get("properties")
        if not isinstance(properties, dict):
            excluded.append(
                {
                    "record_id": None,
                    "site_uuid": None,
                    "status": "malformed",
                    "reason": "source_properties_unavailable",
                }
            )
            continue
        if any(
            properties.get(key) is not None and not isinstance(properties[key], str)
            for key in ("record_id", "site_uuid")
        ):
            raise ValueError("SEAD source identity must be a string or unavailable")
        source_refusal = _sead_source_refusal(properties)
        if source_refusal:
            excluded.append(
                {
                    "record_id": properties.get("record_id"),
                    "site_uuid": properties.get("site_uuid"),
                    "status": "source_identity_refused",
                    "reason": source_refusal,
                }
            )
            continue
        point, geometry_reason = qualify_point_geometry(feature.get("geometry"))
        if point is None:
            raise ValueError(f"SEAD source point is unresolved: {geometry_reason}")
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


def _sead_source_refusal(properties: Mapping[str, object]) -> str:
    if (
        properties.get("source") != "SEAD"
        or properties.get("layer_key") != "sead-temporal-evidence"
    ):
        return "source_identity_mismatch"
    source_url = properties.get("source_url")
    if not isinstance(source_url, str) or not source_url.strip():
        return "source_reference_unavailable"
    return ""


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
        "refused_source_group_count": 0,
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
        if _sead_source_refusal(properties):
            result["refused_source_group_count"] += 1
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
