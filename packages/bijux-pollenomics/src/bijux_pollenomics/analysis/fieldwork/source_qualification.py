"""Qualify native fieldwork values without promoting unavailable measurements."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
import hashlib
import json
import math
from pathlib import Path
from typing import Literal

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
