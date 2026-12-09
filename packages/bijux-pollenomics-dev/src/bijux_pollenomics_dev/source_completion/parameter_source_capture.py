"""Capture bounded inputs for parameter candidate and coverage reports."""

from __future__ import annotations

import hashlib
from pathlib import Path

from bijux_pollenomics.core.filesystem import BoundedInputTree

_MAX_INPUT_BYTES = 32 * 1024 * 1024


def capture(repository: Path, relative: Path) -> tuple[bytes, dict[str, object]]:
    """Bind parsing and reported identity to the same bounded ordinary file."""
    path = repository / relative
    with BoundedInputTree(
        path.parent, max_bytes=_MAX_INPUT_BYTES, max_files=1, selected=path.name
    ) as tree:
        payload = tree.read(path, max_bytes=_MAX_INPUT_BYTES)
        tree.validate()
    return payload, {
        "path": relative.as_posix(),
        "bytes": len(payload),
        "sha256": hashlib.sha256(payload).hexdigest(),
    }
