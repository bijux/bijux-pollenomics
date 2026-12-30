"""Primitive value parsing for SEAD evidence normalization."""

from __future__ import annotations

from collections.abc import Mapping
import math

from ......core.text import clean_optional_text
from .....spatial.country_classification.validation import coordinate_refusal_reason


def parse_optional_float(value: object) -> float | None:
    """Preserve missing numeric fields and refuse malformed or nonfinite values."""
    if isinstance(value, bool):
        raise ValueError("Invalid SEAD numeric value: Boolean")
    text = clean_optional_text(value)
    if not text:
        return None
    try:
        result = float(text)
    except (OverflowError, ValueError) as error:
        raise ValueError("Invalid SEAD numeric value") from error
    if not math.isfinite(result):
        raise ValueError("Invalid SEAD numeric value: nonfinite")
    return result


def parse_int_or_default(value: object, *, default: int = 0) -> int:
    """Use the default only for missing input; refuse malformed declared integers."""
    if isinstance(value, bool):
        raise ValueError("Invalid SEAD integer value: Boolean")
    text = clean_optional_text(value)
    if not text:
        return default
    if isinstance(value, float):
        if not math.isfinite(value) or not value.is_integer():
            raise ValueError("Invalid SEAD integer value")
        return int(value)
    try:
        return int(text)
    except (OverflowError, ValueError) as error:
        raise ValueError("Invalid SEAD integer value") from error


def parse_site_coordinates(row: Mapping[str, object]) -> tuple[float, float] | None:
    """Keep absent coordinates distinct from malformed geographic positions."""
    latitude = parse_optional_float(row.get("latitude_dd"))
    longitude = parse_optional_float(row.get("longitude_dd"))
    # Validate each declared coordinate even when the other is absent.
    reason = coordinate_refusal_reason(
        longitude if longitude is not None else 0.0,
        latitude if latitude is not None else 0.0,
    )
    if reason is not None:
        raise ValueError(f"Invalid SEAD coordinates: {reason}")
    if latitude is None or longitude is None:
        return None
    return latitude, longitude
