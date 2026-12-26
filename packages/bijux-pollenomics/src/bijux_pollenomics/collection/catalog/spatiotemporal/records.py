"""Source posture document observations and exact nonnegative counts."""

from __future__ import annotations

from dataclasses import dataclass
import json
import math
from pathlib import Path

__all__ = [
    "PostureDocument",
    "read_posture_count",
    "read_posture_document",
    "posture_record_refusals",
]


@dataclass(frozen=True)
class PostureDocument:
    """A source document and its read disposition for this report."""

    status: str
    payload: dict[str, object]
    rejected_features: int = 0


def read_posture_document(path: Path, *, geojson: bool = False) -> PostureDocument:
    if not path.exists():
        return PostureDocument("missing", {})
    if not path.is_file():
        return PostureDocument("invalid", {})
    try:
        payload = json.loads(path.read_bytes())
    except (OSError, UnicodeError, json.JSONDecodeError):
        return PostureDocument("invalid", {})
    if not isinstance(payload, dict):
        return PostureDocument("invalid", {})
    if geojson and (
        payload.get("type") != "FeatureCollection"
        or not isinstance(payload.get("features"), list)
    ):
        return PostureDocument("invalid", {})
    empty = not payload.get("features") if geojson else not payload
    features = payload.get("features", []) if geojson else []
    assert isinstance(features, list)
    rejected = sum(not isinstance(feature, dict) for feature in features)
    return PostureDocument("empty" if empty else "available", payload, rejected)


def _load_json(path: Path) -> dict[str, object]:
    return _read_document(path).payload


def _geojson_features(payload: dict[str, object]) -> list[dict[str, object]]:
    features = payload.get("features")
    if not isinstance(features, list):
        return []
    return [feature for feature in features if isinstance(feature, dict)]


def _document_refusals(documents: dict[str, PostureDocument]) -> tuple[str, ...]:
    reasons = []
    for name, document in documents.items():
        if document.status in {"missing", "invalid"}:
            reasons.append(f"{name}_{document.status}")
        if document.rejected_features:
            reasons.append(f"{name}_invalid_features")
    return tuple(reasons)


def _available_feature_count(document: PostureDocument) -> int | None:
    if document.status in {"missing", "invalid"}:
        return None
    return len(_geojson_features(document.payload))


def _feature_has_numeric_interval(feature: dict[str, object]) -> bool:
    """Include explicitly bounded point dates in the legacy closed-bounds total."""
    return _temporal_observation_posture(feature) in {"point", "interval"}


def _dict(value: object) -> dict[str, object]:
    return value if isinstance(value, dict) else {}


def read_posture_count(value: object) -> int | None:
    """Read an exact nonnegative count; missing and malformed remain unknown."""
    if type(value) is int and value >= 0:
        return value
    if isinstance(value, str) and value.isascii() and value.isdecimal():
        try:
            return int(value)
        except ValueError:
            return None
    return None


def _temporal_observation_posture(feature: object) -> str:
    """Classify declared BP support without promoting partial or invalid values."""
    if not isinstance(feature, dict) or not isinstance(feature.get("properties"), dict):
        return "invalid"
    properties = feature["properties"]
    start = properties.get("time_start_bp")
    end = properties.get("time_end_bp")
    mean = properties.get("time_mean_bp")
    values = (start, end, mean)
    if any(
        value is not None
        and (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or (isinstance(value, float) and not math.isfinite(value))
        )
        for value in values
    ):
        return "invalid"
    if start is not None and end is not None:
        if start > end:
            return "invalid"
        return "point" if start == end else "interval"
    return "unknown" if all(value is None for value in values) else "partial"


# Compatibility names for the existing source producers.
_read_document = read_posture_document
_int = read_posture_count


def posture_record_refusals(payload: dict[str, object]) -> tuple[str, ...]:
    """Validate optional registry fields while allowing absent legacy metadata."""
    invalid = []
    availability = payload.get("availability_status")
    if "availability_status" in payload and (
        not isinstance(availability, str)
        or availability
        not in {
            "available",
            "available_with_limitations",
            "review_required",
            "refused",
            "unavailable",
        }
    ):
        invalid.append("availability_status_invalid")
    for field in ("refusal_reasons", "caveats"):
        if field in payload:
            values = payload[field]
            if not isinstance(values, (list, tuple)) or any(
                not isinstance(value, str) for value in values
            ):
                invalid.append(f"{field}_invalid")
    for field in ("record_count", "numeric_interval_record_count"):
        value = payload.get(field)
        if value is not None and (type(value) is not int or value < 0):
            invalid.append(f"{field}_invalid")
    for field in (
        "temporal_dispositions",
        "source_rejected_features",
        "detail_metrics",
        "source_document_status",
    ):
        if field not in payload:
            continue
        values = payload[field]
        if not isinstance(values, dict):
            invalid.append(f"{field}_invalid")
            continue
        for key, value in values.items():
            valid = isinstance(key, str) and bool(key.strip())
            if field == "source_document_status":
                valid = (
                    valid
                    and isinstance(value, str)
                    and value in {"missing", "invalid", "empty", "available"}
                )
            else:
                valid = valid and (
                    (value is None and field == "detail_metrics")
                    or (type(value) is int and value >= 0)
                )
                if field == "temporal_dispositions":
                    valid = valid and key in {
                        "point",
                        "interval",
                        "partial",
                        "unknown",
                        "invalid",
                    }
            if not valid:
                invalid.append(f"{field}_invalid")
                break
    if availability == "available":
        reasons = payload.get("refusal_reasons")
        statuses = payload.get("source_document_status")
        if (isinstance(reasons, (list, tuple)) and reasons) or (
            isinstance(statuses, dict)
            and any(value in ("missing", "invalid") for value in statuses.values())
        ):
            invalid.append("availability_refusal_conflict")
    return tuple(invalid)
