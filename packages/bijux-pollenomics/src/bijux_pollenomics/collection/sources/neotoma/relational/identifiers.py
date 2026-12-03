"""Deterministic source and derived relational identifiers."""

from __future__ import annotations

from collections.abc import Mapping
import hashlib
import json
import math

from .....core.text import clean_optional_text


def optional_source_id(value: object) -> str | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float) and math.isfinite(value) and value.is_integer():
        return str(int(value))
    text = clean_optional_text(value)
    return text or None


def invalid_source_reference(value: object) -> bool:
    """Identify non-scalar JSON source IDs without coercing their meaning."""
    return isinstance(value, (Mapping, list))


def invalid_source_taxon_reference(value: object) -> bool:
    """Reject boolean taxon identifiers as well as non-scalar references."""
    return isinstance(value, bool) or invalid_source_reference(value)


def invalid_default_chronology_reference(value: object) -> bool:
    """Distinguish an explicit invalid default from an absent source reference."""
    return isinstance(value, bool) or invalid_source_reference(value)


def source_reference_matches(source_id: object, reference: object) -> bool:
    """Require an identified source entity before matching its native reference."""
    if invalid_source_reference(source_id) or invalid_source_reference(reference):
        return False
    identity = optional_source_id(source_id)
    selected = optional_source_id(reference)
    return identity is not None and selected is not None and identity == selected


def digest(value: object) -> str:
    payload = json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()
