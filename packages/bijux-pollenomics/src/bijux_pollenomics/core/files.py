from __future__ import annotations

from collections.abc import Iterable
import json
from pathlib import Path

from .filesystem import OwnedTreeWriter


def _validate_json_object_keys(value: object, active: set[int]) -> None:
    if not isinstance(value, (dict, list, tuple)):
        return
    identity = id(value)
    if identity in active:
        raise ValueError("Circular reference detected")
    active.add(identity)
    try:
        children: Iterable[object]
        if isinstance(value, dict):
            if any(not isinstance(key, str) for key in value):
                raise TypeError("JSON object keys must be strings")
            children = value.values()
        else:
            children = value
        for child in children:
            _validate_json_object_keys(child, active)
    finally:
        active.remove(identity)


def write_json(
    path: Path, payload: object, *, writer: OwnedTreeWriter | None = None
) -> None:
    """Write JSON with string object keys, stable formatting and finite numbers.

    Callers should represent missing values with ``None`` and record their reason
    in the surrounding data contract. Serialization and UTF-8 encoding failures
    leave the destination untouched; later I/O failures are not atomic.
    """
    _validate_json_object_keys(payload, set())
    content = json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False)
    content.encode("utf-8")
    write_text(path, content, writer=writer)


def write_text(
    path: Path, content: str, *, writer: OwnedTreeWriter | None = None
) -> None:
    """Write UTF-8 text content."""
    if writer is None:
        path.write_text(content, encoding="utf-8")
    else:
        writer.write_bytes(
            path.relative_to(writer.root).as_posix(), content.encode("utf-8")
        )
