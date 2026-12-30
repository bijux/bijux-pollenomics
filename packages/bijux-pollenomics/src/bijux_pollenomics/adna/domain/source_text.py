"""Source text boundaries for optional evidence and required native identities."""

from __future__ import annotations

from collections.abc import Mapping


def optional_source_text(value: object) -> str | None:
    """Retain actual nonblank text without turning null into a source value."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise TypeError("Source text must be a string or null")
    text = value.strip()
    return text or None


def required_source_text(value: object, field: str) -> str:
    """Require an explicit nonblank owner identity."""
    text = optional_source_text(value)
    if text is None:
        raise ValueError(f"{field} requires a source identity")
    return text


def source_text_or_empty(value: object) -> str:
    """Preserve an original text token and represent an absent display field as blank."""
    if value is None:
        return ""
    if not isinstance(value, str):
        raise TypeError("Source text must be a string or null")
    return value


def source_reference(row: Mapping[str, object], prefix: str) -> tuple[str, str] | None:
    """Return the declared path and locator only when both identify a source."""
    path = row.get(f"{prefix}_path")
    locator = row.get(f"{prefix}_locator")
    if not isinstance(path, str) or not isinstance(locator, str):
        return None
    path, locator = path.strip(), locator.strip()
    return (path, locator) if path and locator else None
