"""Classify native Neotoma chronology-default assertions without coercion."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal

DefaultAssertion = Literal["asserted", "not_asserted", "unrecorded", "malformed"]


def native_default_assertion(metadata: object) -> DefaultAssertion:
    """Distinguish literal Booleans, missing assertions, and malformed values."""
    if metadata is None:
        return "unrecorded"
    if not isinstance(metadata, Mapping):
        return "malformed"
    value = metadata.get("isdefault")
    if value is None:
        return "unrecorded"
    if value is True:
        return "asserted"
    if value is False:
        return "not_asserted"
    return "malformed"
