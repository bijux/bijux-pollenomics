"""Shared admission output containment without source-specific assumptions."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from ..ownership import canonical_root, roots_overlap


def checked_output_directory(path: Path, *, input_roots: Sequence[Path]) -> Path:
    """Refuse source overlap and symlink traversal before creating output."""
    destination = canonical_root(path)
    for root in input_roots:
        if roots_overlap(destination, canonical_root(root)):
            raise ValueError("Admission output must not overlap a source authority")
    if destination.exists():
        raise FileExistsError(destination)
    return destination
