"""Preserve edited layout notes and reject observable publication conflicts."""

from __future__ import annotations

from hashlib import sha256
import os
from pathlib import Path

# Exact retained generated bodies are eligible for one-way marked regeneration.
# A similar heading or an edited historical body does not establish ownership.
_LEGACY_READMES = {
    "human-source-view": frozenset(
        {"39a1c7a02665b3e5bd05fca592cb52a38075034c5c3d78685153126a0c7239ea"}
    ),
    "data-root": frozenset(
        {"36e86ed4f5323159ac3e0ec118047f3d30abfb6bfa861ab8fd5654e0d40fa627"}
    ),
}


def mark_layout_readme(body: str, kind: str) -> str:
    """Record the generated body so subsequent user edits are not overwritten.

    This is an editing contract, not source authentication or a rights decision.
    """
    digest = sha256(body.encode("utf-8")).hexdigest()
    return f"{body}\n<!-- bijux-layout:{kind}:sha256={digest} -->\n"


def preflight_layout_readme(path: Path, kind: str) -> None:
    """Require a writable managed destination and an unedited known body."""
    if kind not in _LEGACY_READMES:
        raise ValueError("Unknown generated layout README kind")
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError(f"managed layout README must be a regular file: {path}")
    parent = path.parent
    while not parent.exists() and not parent.is_symlink():
        parent = parent.parent
    if parent.is_symlink() or not parent.is_dir():
        raise ValueError("managed layout README parent must be a non-symlink directory")
    if not os.access(parent, os.W_OK | os.X_OK):
        raise ValueError("managed layout README parent is not writable")
    if not path.exists():
        return
    if not os.access(path, os.W_OK):
        raise ValueError("managed layout README is not writable")
    try:
        raw = path.read_bytes()
        content = raw.decode("utf-8")
    except (OSError, UnicodeError) as error:
        raise ValueError("managed layout README cannot be read") from error
    if sha256(raw).hexdigest() in _LEGACY_READMES[kind]:
        return
    body, separator, _ = content.rpartition(f"\n<!-- bijux-layout:{kind}:sha256=")
    if not separator or mark_layout_readme(body, kind) != content:
        raise ValueError(
            "layout README contains unrecognized content or edits; preserve it before generation"
        )
