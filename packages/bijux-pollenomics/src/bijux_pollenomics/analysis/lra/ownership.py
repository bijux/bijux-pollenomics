"""Canonical root admission for LRA filesystem ownership boundaries."""

from __future__ import annotations

from pathlib import Path


def canonical_root(path: Path) -> Path:
    """Refuse aliases and linked components, including dangling links.

    This admission check is not an atomic attachment guarantee. Callers that
    create or publish files must also hold the appropriate directory capability.
    """
    absolute = Path(path).absolute()
    for component in (absolute, *absolute.parents):
        if component.is_symlink():
            raise ValueError("LRA root must not traverse symlinks")
    if ".." in absolute.parts:
        raise ValueError("LRA root overlap or noncanonical path is not allowed")
    return absolute


def roots_overlap(left: Path, right: Path) -> bool:
    """Compare already-admitted roots without assuming source authorization."""
    return left == right or left.is_relative_to(right) or right.is_relative_to(left)
