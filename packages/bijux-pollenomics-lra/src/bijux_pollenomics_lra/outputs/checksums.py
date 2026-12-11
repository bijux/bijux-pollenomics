"""Outputs checksums for the LRA engine."""

from __future__ import annotations

import json
from pathlib import Path

from bijux_pollenomics_lra.provenance.identity import sha256_file


def _write_checksum_manifest(directory: Path) -> Path:
    """Write relative file sizes and SHA-256 digests for an output directory.

    Exclude the checksum manifest itself so the manifest is stable across
    repeated writes to an otherwise unchanged directory.
    """
    files = sorted(
        path
        for path in directory.rglob("*")
        if path.is_file() and path.name != "checksums.json"
    )
    manifest = {
        str(path.relative_to(directory)): {
            "sha256": sha256_file(path),
            "bytes": path.stat().st_size,
        }
        for path in files
    }
    destination = directory / "checksums.json"
    destination.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return destination


def _validate_checksum_tree(directory: Path) -> None:
    """Verify every nested bundle's complete file inventory and recorded bytes."""
    entries = list(directory.rglob("*"))
    if directory.is_symlink() or any(path.is_symlink() for path in entries):
        raise ValueError("Staged bundle contains a symbolic link")
    if any(not path.is_file() and not path.is_dir() for path in entries):
        raise ValueError("Staged bundle contains a non-regular entry")
    manifests = [path for path in entries if path.name == "checksums.json"]
    if directory / "checksums.json" not in manifests:
        raise ValueError("Staged bundle checksum manifest is missing")
    for manifest_path in manifests:
        root = manifest_path.parent
        recorded = json.loads(manifest_path.read_text(encoding="utf-8"))
        if not isinstance(recorded, dict):
            raise ValueError("Staged bundle checksum manifest is invalid")
        files = {
            str(path.relative_to(root)): path
            for path in root.rglob("*")
            if path.is_file() and path.name != "checksums.json"
        }
        if set(recorded) != set(files):
            raise ValueError("Staged bundle checksum inventory differs")
        for name, path in files.items():
            if recorded[name] != {
                "sha256": sha256_file(path),
                "bytes": path.stat().st_size,
            }:
                raise ValueError("Staged bundle checksum differs from file content")
