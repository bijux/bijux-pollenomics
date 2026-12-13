"""Unambiguous finite JSON decoding for AADR source evidence."""

from __future__ import annotations

import json
from typing import Any


def decode_aadr_json(raw: bytes | str, *, label: str) -> Any:
    """Reject duplicate members at any depth and nonfinite JSON numbers."""

    def unique(items: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in items:
            if key in result:
                raise ValueError(f"AADR {label} contains a duplicate key")
            result[key] = value
        return result

    value = json.loads(raw, object_pairs_hook=unique)
    json.dumps(value, allow_nan=False)
    return value
