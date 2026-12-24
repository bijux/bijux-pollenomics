"""Bind discovery feature payloads to their site and temporal owners."""

import json
from typing import Any

from ...catalog.discovery_temporal import unresolved_discovery_semantics


def validate_discovery_payload(
    feature: dict[str, Any],
    site: dict[str, Any],
    temporal: dict[str, Any] | None,
    *,
    site_id: str,
    fallback: bool,
) -> None:
    """Check source-owned identity and temporal values without inferring dates."""
    properties = feature["properties"]
    site_properties = site["properties"]
    if (
        properties.get("country") != "Sweden"
        or any(
            key not in properties
            or key not in site_properties
            or not _same_json(properties[key], site_properties[key])
            for key in ("country", "name", "source_url", "site_uuid")
        )
        or "geometry" not in feature
        or "geometry" not in site
        or not _same_json(feature["geometry"], site["geometry"])
    ):
        raise ValueError(
            "SEAD candidate discovery feature site payload differs from source"
        )
    if temporal is not None:
        temporal_properties = temporal["properties"]
        if any(
            key not in properties
            or key not in temporal_properties
            or not _same_json(properties[key], temporal_properties[key])
            for key in (
                "record_count",
                "time_start_bp",
                "time_end_bp",
                "time_mean_bp",
                "time_label",
                "temporal_semantics",
            )
        ):
            raise ValueError(
                "SEAD candidate discovery feature temporal payload differs from source"
            )
    elif fallback:
        semantics = properties.get("temporal_semantics")
        if (
            any(
                key not in properties or not _same_json(properties[key], None)
                for key in ("time_start_bp", "time_end_bp", "time_mean_bp")
            )
            or not _same_json(properties.get("record_count"), 1)
            or properties.get("time_label") != ""
            or not isinstance(semantics, dict)
            or not _same_json(semantics, unresolved_discovery_semantics(site_id))
        ):
            raise ValueError("SEAD candidate discovery unresolved fallback differs")


def _same_json(left: object, right: object) -> bool:
    return json.dumps(left, sort_keys=True, allow_nan=False) == json.dumps(
        right, sort_keys=True, allow_nan=False
    )
