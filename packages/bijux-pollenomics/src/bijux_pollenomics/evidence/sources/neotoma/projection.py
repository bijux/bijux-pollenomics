"""Compare projected observation fields with any embedded native payload."""

from collections.abc import Mapping
import json


def canonical(value: object) -> str:
    """Compare embedded and projected JSON values without type coercion."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def source_payload_is_consistent(
    observation: Mapping[str, object],
    *,
    require_specimen: bool,
    require_identity: bool = False,
) -> bool:
    """Check correspondence only; the embedded payload is not authenticated here."""
    if "source_payload" not in observation:
        return True
    payload = observation["source_payload"]
    if not isinstance(payload, Mapping):
        return False
    status = (
        "not_provided_by_source"
        if "value" not in payload
        else "source_null"
        if payload["value"] is None
        else "reported_value"
    )
    try:
        if (
            "source_value" not in observation
            or "source_unit" not in observation
            or canonical(observation["source_value"]) != canonical(payload.get("value"))
            or canonical(observation["source_unit"]) != canonical(payload.get("units"))
            or observation.get("detection_status") != status
        ):
            return False
        if require_specimen and any(
            source_field not in payload
            or projection_field not in observation
            or canonical(payload[source_field])
            != canonical(observation[projection_field])
            for source_field, projection_field in (
                ("element", "source_element"),
                ("elementtype", "source_element_type"),
            )
        ):
            return False
        if require_identity and any(
            source_field not in payload
            or projection_field not in observation
            or canonical(payload[source_field])
            != canonical(observation[projection_field])
            for source_field, projection_field in (
                ("taxonid", "source_taxon_id"),
                ("variablename", "source_reported_name"),
                ("ecologicalgroup", "source_ecological_group"),
            )
        ):
            return False
    except (TypeError, ValueError):
        return False
    return True
