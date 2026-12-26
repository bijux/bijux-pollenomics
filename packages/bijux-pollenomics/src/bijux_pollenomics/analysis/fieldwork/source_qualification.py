"""Qualify native fieldwork values without promoting unavailable measurements."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
import hashlib
import json
import math
from pathlib import Path
from typing import Literal

from bijux_pollenomics.collection.spatial.country_classification.validation import (
    coordinate_refusal_reason,
)

from .candidate_accounting import _finite, _identity, _unique

AreaStatus = Literal[
    "unit_declared",
    "missing",
    "invalid_type",
    "non_finite",
    "negative",
    "unit_mismatch",
    "unit_unverified",
    "underflow",
]


def source_country_disposition(feature: object, country: str) -> str | None:
    """Account for records whose country cannot be selected from the source."""
    if not isinstance(feature, dict):
        return "source_feature_not_object"
    properties = feature.get("properties")
    if not isinstance(properties, dict):
        return "source_properties_unavailable"
    value = properties.get("country")
    if not isinstance(value, str) or not value.strip():
        return "source_country_unavailable"
    if value.strip() != country:
        return "source_country_not_selected"
    return None


def qualify_point_geometry(
    geometry: object,
) -> tuple[tuple[float, float] | None, str | None]:
    """Check declared geographic point coordinates without wrapping or coercion."""
    if not isinstance(geometry, dict) or geometry.get("type") != "Point":
        return None, "point_geometry_unavailable"
    coordinates = geometry.get("coordinates")
    if not isinstance(coordinates, list) or len(coordinates) < 2:
        return None, "coordinate_pair_unavailable"
    longitude, latitude = coordinates[:2]
    if not isinstance(longitude, (int, float)) or not isinstance(
        latitude, (int, float)
    ):
        return None, "non_numeric_coordinate"
    reason = coordinate_refusal_reason(longitude, latitude)
    if reason:
        return None, reason
    return (float(longitude), float(latitude)), None


def geometry_coordinate_refusal(geometry: object) -> str | None:
    """Validate all declared lon/lat positions without changing source geometry."""
    if not isinstance(geometry, dict):
        return "geometry_unavailable"
    kind = geometry.get("type")
    if not isinstance(kind, str) or kind not in {"Point", "Polygon", "MultiPolygon"}:
        return "geometry_type_unsupported"

    def inspect(value: object) -> str | None:
        if not isinstance(value, (list, tuple)) or not value:
            return "coordinate_structure_invalid"
        if not isinstance(value[0], (list, tuple)):
            if len(value) < 2:
                return "coordinate_structure_invalid"
            longitude, latitude = value[:2]
            if not isinstance(longitude, (int, float)) or not isinstance(
                latitude, (int, float)
            ):
                return "non_numeric_coordinate"
            return coordinate_refusal_reason(longitude, latitude)
        for child in value:
            reason = inspect(child)
            if reason:
                return reason
        return None

    return inspect(geometry.get("coordinates"))


class SourceFloat(float):
    """A JSON float with its source token retained for underflow checks."""

    source_token: str

    def __new__(cls, token: str) -> SourceFloat:
        value = super().__new__(cls, token)
        value.source_token = token
        return value


def qualify_svar_area(
    value: object, unit: object = None
) -> tuple[float | None, AreaStatus]:
    """Validate the normalized SVAR ``area_km2`` literal and any explicit unit."""
    if value is None:
        return None, "missing"
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None, "invalid_type"
    try:
        area = float(value)
    except OverflowError:
        return None, "non_finite"
    if not math.isfinite(area):
        return None, "non_finite"
    if isinstance(value, SourceFloat) and area == 0:
        try:
            if not Decimal(value.source_token).is_zero():
                return None, "underflow"
        except InvalidOperation:
            return None, "invalid_type"
    if area < 0:
        return None, "negative"
    if unit is None:
        return None, "unit_unverified"
    if unit != "km2":
        return None, "unit_mismatch"
    return area, "unit_declared"


def read_svar_area_literals(
    path: Path, *, expected_sha256: str, selected_ids: set[str]
) -> dict[str, tuple[object, object]]:
    """Recover area tokens from the same source bytes as the historical screen."""
    source = path.read_bytes()
    if hashlib.sha256(source).hexdigest() != expected_sha256:
        raise ValueError("SVAR registry changed during area qualification")
    payload = json.loads(
        source,
        object_pairs_hook=_unique,
        parse_float=SourceFloat,
        parse_constant=_finite,
    )
    areas: dict[str, tuple[object, object]] = {}
    for feature in payload["features"]:
        if not isinstance(feature, dict) or not isinstance(
            feature.get("properties"), dict
        ):
            continue
        properties = feature["properties"]
        identity, _ = _identity(properties)
        if identity not in selected_ids:
            continue
        if identity in areas:
            raise ValueError("SVAR selected area identity is ambiguous")
        areas[identity] = (properties.get("area_km2"), properties.get("area_unit"))
    if areas.keys() != selected_ids:
        raise ValueError("SVAR selected area source is incomplete")
    return areas
