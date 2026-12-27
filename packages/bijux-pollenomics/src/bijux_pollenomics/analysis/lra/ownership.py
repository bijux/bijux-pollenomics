"""Canonical root admission for LRA filesystem ownership boundaries."""

from __future__ import annotations

from pathlib import Path

from ...core.filesystem.anchors import identity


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
    """Compare canonical roots and existing physical ancestor identities.

    Identity observations detect aliases such as hard links and mounted directory
    aliases. They do not pin attachments; mutating callers must retain anchors.
    """
    if left == right or left.is_relative_to(right) or right.is_relative_to(left):
        return True

    def observed(path: Path) -> tuple[int, int, int] | None:
        try:
            return identity(path.lstat())
        except (FileNotFoundError, NotADirectoryError):
            return None

    left_id, right_id = observed(left), observed(right)
    return bool(
        (
            left_id is not None
            and left_id in (observed(p) for p in (right, *right.parents))
        )
        or (
            right_id is not None
            and right_id in (observed(p) for p in (left, *left.parents))
        )
    )
