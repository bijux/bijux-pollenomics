"""Primitive value parsing for SEAD evidence normalization."""

from __future__ import annotations

import math

from ......core.text import clean_optional_text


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
