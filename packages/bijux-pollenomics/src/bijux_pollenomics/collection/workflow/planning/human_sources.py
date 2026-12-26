"""Read-only availability observations and conflict checks for human views."""

from __future__ import annotations

import json
import os
from pathlib import Path

from ...sources.aadr.resolution import validate_release_version
from .layout_publication import preflight_layout_readme

HUMAN_SPECIES_PATH = Path("adna/species/homo_sapiens")
HUMAN_SOURCE_LINK = "../../../../aadr"
HUMAN_LAYOUT_DIRECTORIES = ("raw", "normalized", "manifests", "reports", "review")


def preflight_human_layout(output_root: Path, version: str) -> None:
    """Reject known destination conflicts before changing a managed view.

    This checks the observed filesystem, not concurrent writer exclusion.
    Source availability is deliberately not required to create a planned view.
    """
    validate_release_version(version)
    root = Path(output_root)
    species = root / HUMAN_SPECIES_PATH
    directories = (
        root,
        root / "adna",
        root / "adna/species",
        species,
        *(species / name for name in HUMAN_LAYOUT_DIRECTORIES),
    )
    for directory in directories:
        if directory.is_symlink():
            raise ValueError(
                f"managed human layout directory cannot be a symlink: {directory}"
            )
        if directory.exists() and not directory.is_dir():
            raise ValueError(
                f"managed human layout path must be a directory: {directory}"
            )
        if directory.exists() and not os.access(directory, os.W_OK | os.X_OK):
            raise ValueError("managed human layout directory is not writable")
    link = species / "raw/aadr"
    if link.is_symlink():
        if link.readlink().as_posix() != HUMAN_SOURCE_LINK:
            raise ValueError(f"unexpected Homo sapiens raw AADR symlink target: {link}")
    elif link.exists():
        raise ValueError(f"expected Homo sapiens raw AADR path to be a symlink: {link}")
    preflight_layout_readme(species / "README.md", "human-source-view")


def _file_status(root: Path, relative: Path, *, release: str | None = None) -> str:
    path = root / relative
    if root.is_symlink():
        return "invalid source path; symlink not inspected"
    current = root
    for component in relative.parts:
        current /= component
        if current.is_symlink():
            return "invalid source path; symlink not inspected"
        if current != path and current.exists() and not current.is_dir():
            return "invalid source path; parent is not a directory"
    if not path.exists():
        return "missing"
    if not path.is_file():
        return "invalid source path; not a regular file"
    try:
        with path.open("rb") as stream:
            if not stream.read(1):
                return "empty file"
            if release is None:
                return "readable file; contents not validated"
            stream.seek(0)
            raw = stream.read(1024 * 1024 + 1)
        if len(raw) > 1024 * 1024:
            return "release identity not inspected; manifest exceeds 1 MiB"
        payload = json.loads(raw)
    except (OSError, UnicodeError, json.JSONDecodeError):
        return "invalid release identity" if release is not None else "unreadable"
    if (
        not isinstance(payload, dict)
        or payload.get("source") != "AADR"
        or payload.get("requested_version") != release
    ):
        return "invalid release identity"
    return "readable; release label matches"


def human_material_state(version: str, output_root: Path | None) -> str:
    """Describe requested paths without promoting file presence to admission."""
    validate_release_version(version)
    paths = (
        (f"raw/aadr/{version}/release_manifest.json", "release identity"),
        (f"raw/aadr/{version}/1240k/{version}.1240K.aadr.PUB.anno", "1240K annotation"),
        (
            f"raw/aadr/{version}/ho/{version}.HO.aadr.PUB.anno",
            "Human Origins annotation",
        ),
        (f"review/aadr_{version}_source_accountability.json", "accountability receipt"),
    )
    rows = []
    for index, (display, purpose) in enumerate(paths):
        if output_root is None:
            status = "planned; not inspected"
        else:
            relative = (
                Path("aadr") / Path(display).relative_to("raw/aadr")
                if index < 3
                else HUMAN_SPECIES_PATH / display
            )
            status = _file_status(
                output_root, relative, release=version if index == 0 else None
            )
        rows.append(
            f"| `{display}` | {status} | requested {purpose}; validation and admission are separate |"
        )
    if output_root is None:
        link_status = "planned; not inspected"
    elif (output_root / "aadr").is_symlink():
        link_status = "invalid source path; symlink not inspected"
    elif not (output_root / "aadr").exists():
        link_status = "link target missing"
    else:
        link_status = (
            "source directory exists"
            if (output_root / "aadr").is_dir()
            else "invalid source path"
        )
    rows.insert(
        0,
        f"| `raw/aadr` | {link_status} | planned source-family link; not a release or rights decision |",
    )
    for name in ("normalized", "manifests", "reports"):
        status = (
            "planned; not inspected"
            if output_root is None
            else "directory exists; contents not qualified"
        )
        if (
            output_root is not None
            and not (output_root / HUMAN_SPECIES_PATH / name).is_dir()
        ):
            status = "missing directory"
        rows.append(
            f"| `{name}/` | {status} | inspect the governed members before claiming lifecycle completeness |"
        )
    return "\n".join(rows)
