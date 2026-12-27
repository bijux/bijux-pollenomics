"""Outputs checksums for the LRA engine."""

from __future__ import annotations

import json
from pathlib import Path

from bijux_pollenomics_lra.provenance.identity import sha256_file


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Reject ambiguous JSON members at every object nesting level."""
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Staged bundle checksum manifest has duplicate keys")
        result[key] = value
    return result


def _regular_entries(directory: Path) -> list[Path]:
    """Reject linked and nonordinary members before inspecting file bytes."""
    entries = list(directory.rglob("*"))
    if directory.is_symlink() or any(path.is_symlink() for path in entries):
        raise ValueError("Staged bundle contains a symbolic link")
    if any(not path.is_file() and not path.is_dir() for path in entries):
        raise ValueError("Staged bundle contains a non-regular entry")
    return entries


def _write_checksum_manifest(directory: Path) -> Path:
    """Write relative file sizes and SHA-256 digests for an output directory.

    Exclude the checksum manifest itself so the manifest is stable across
    repeated writes to an otherwise unchanged directory.
    """
    files = sorted(
        path
        for path in _regular_entries(directory)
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
    """Verify the root and every present nested inventory and recorded bytes.

    A nested directory is not assumed to be a bundle solely because it exists;
    any nested manifest that is present is independently verified.
    """
    entries = _regular_entries(directory)
    manifests = [path for path in entries if path.name == "checksums.json"]
    if directory / "checksums.json" not in manifests:
        raise ValueError("Staged bundle checksum manifest is missing")
    for manifest_path in manifests:
        root = manifest_path.parent
        recorded = json.loads(
            manifest_path.read_text(encoding="utf-8"), object_pairs_hook=_unique_object
        )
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
            entry = recorded[name]
            if (
                not isinstance(entry, dict)
                or type(entry.get("bytes")) is not int
                or entry["bytes"] < 0
            ):
                raise ValueError("Staged bundle checksum byte count is invalid")
            if recorded[name] != {
                "sha256": sha256_file(path),
                "bytes": path.stat().st_size,
            }:
                raise ValueError("Staged bundle checksum differs from file content")
