"""Versioned identity of the files in a captured source tree."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
from stat import S_ISDIR, S_ISREG

from ..contracts.models import SOURCE_INVENTORY_ENCODING

__all__ = ["SourceHashes", "build_source_hashes"]


@dataclass(frozen=True)
class SourceHashes:
    source: str
    snapshot_sha256: str
    normalized_sha256: str

    def as_receipt(self) -> dict[str, str]:
        """Export the inventory encoding alongside each digest."""
        return {
            "source": self.source,
            "inventory_encoding": SOURCE_INVENTORY_ENCODING,
            "snapshot_sha256": self.snapshot_sha256,
            "normalized_sha256": self.normalized_sha256,
        }


def _signature(info: os.stat_result) -> tuple[int, ...]:
    return (
        info.st_dev,
        info.st_ino,
        info.st_mode,
        info.st_size,
        info.st_mtime_ns,
        info.st_ctime_ns,
    )


def _file_inventory(root: Path) -> dict[Path, tuple[int, ...]]:
    if root.is_symlink():
        raise ValueError(f"Source inventory root is a symbolic link: {root}")
    if not root.exists():
        return {}
    if not root.is_dir():
        raise ValueError(f"Source inventory root is not a directory: {root}")

    inventory = {}
    for path in root.rglob("*"):
        if path.name == ".DS_Store":
            continue
        info = path.lstat()
        if S_ISREG(info.st_mode):
            inventory[path.relative_to(root)] = _signature(info)
        elif not S_ISDIR(info.st_mode):
            raise ValueError(f"Source inventory member is not a regular file: {path}")
    return inventory


def _file_digest(path: Path, signature: tuple[int, ...]) -> str:
    with path.open("rb") as source:
        if _signature(os.fstat(source.fileno())) != signature:
            raise ValueError(f"Source inventory member changed before reading: {path}")
        digest = hashlib.file_digest(source, "sha256").hexdigest()
        if _signature(os.fstat(source.fileno())) != signature:
            raise ValueError(f"Source inventory member changed while reading: {path}")
    return digest


def _inventory_digest(rows: list[tuple[str, int, str]]) -> str:
    # JSON arrays frame record and path boundaries independently of file bytes.
    encoded = json.dumps(
        [SOURCE_INVENTORY_ENCODING, rows], ensure_ascii=True, separators=(",", ":")
    ).encode("ascii")
    return hashlib.sha256(encoded).hexdigest()


def build_source_hashes(
    *, source_output_roots: dict[str, str], selected_sources: tuple[str, ...]
) -> dict[str, SourceHashes]:
    """Capture each file once and project each source's snapshot and normalized views."""
    hashes: dict[str, SourceHashes] = {}
    for source in selected_sources:
        root = Path(source_output_roots[source])
        inventory = _file_inventory(root)
        snapshot: list[tuple[str, int, str]] = []
        normalized: list[tuple[str, int, str]] = []
        for path, signature in sorted(
            inventory.items(), key=lambda item: item[0].as_posix()
        ):
            size = signature[3]
            digest = _file_digest(root / path, signature)
            snapshot.append((path.as_posix(), size, digest))
            if len(path.parts) > 1 and path.parts[0] == "normalized":
                normalized.append(
                    (path.relative_to("normalized").as_posix(), size, digest)
                )
        if _file_inventory(root) != inventory:
            raise ValueError(f"Source inventory changed during capture: {root}")
        hashes[source] = SourceHashes(
            source=source,
            snapshot_sha256=_inventory_digest(snapshot),
            normalized_sha256=_inventory_digest(normalized),
        )
    return hashes
