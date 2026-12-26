"""Source posture document observations and exact nonnegative counts."""

from __future__ import annotations

from dataclasses import dataclass
import json
import math
from pathlib import Path

__all__ = ["PostureDocument", "read_posture_count", "read_posture_document"]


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
