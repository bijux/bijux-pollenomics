"""Acquire and publish complete release-owned annotation metadata."""

from __future__ import annotations

from collections.abc import Callable
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re

from ....core.filesystem import BoundedInputTree, OwnedTreeWriter
from ....core.http import BINARY_MAX_BYTES
from .access_evidence import (
    ACCESS_EVIDENCE_SCHEMA,
    SIZE_EVIDENCE_SCHEMA,
    validate_access_evidence,
)
from .access_evidence import (
    access_evidence as build_access_evidence,
)
from .constants import (
    AADR_DATAVERSE_PERSISTENT_ID,
    AADR_DOWNLOAD_URL_TEMPLATE,
    REQUEST_HEADERS,
)
from .models import AadrAnnoDownloadReport, AadrAnnoFile, AadrReleaseResolution
from .publication import (
    MANIFEST_MAX_BYTES,
    ManifestOutput,
    json_document,
    publish_release,
    release_namespace,
)
from .resolution import resolve_aadr_release, validate_release_version

# Release metadata cannot raise the operational ceiling for in-memory acquisition.
AADR_ANNO_MAX_BYTES = 256 * 1024 * 1024


def download_aadr_anno_files(
    output_root: Path,
    version: str,
    *,
    fetch_binary_fn: Callable[..., bytes],
    fetch_release_history_metadata_fn: Callable[[], dict[str, object]],
    write_json_fn: Callable[[Path, object], None],
    access_evidence: bool = False,
    size_evidence: bool = False,
) -> AadrAnnoDownloadReport:
    """Download public .anno files after preflighting the operational byte ceiling."""
    output_root = Path(output_root)
    version_dir = output_root / validate_release_version(version)
    if type(access_evidence) is not bool or type(size_evidence) is not bool:
        raise ValueError("AADR access evidence option must be a boolean")
    if size_evidence and not access_evidence:
        raise ValueError("AADR size evidence requires selected-entry access evidence")

    resolution = resolve_aadr_release(
        version=version,
        metadata=fetch_release_history_metadata_fn(),
        capture_access_evidence=access_evidence,
    )
    for anno_file in resolution.anno_files:
        if anno_file.filesize is not None and (
            type(anno_file.filesize) is not int or anno_file.filesize < 0
        ):
            raise ValueError("AADR filesize must be a nonnegative integer or unknown")
        if anno_file.filesize is not None and anno_file.filesize > AADR_ANNO_MAX_BYTES:
            raise ValueError(
                f"AADR anno operational byte ceiling exceeded for {anno_file.filename}: "
                f"{anno_file.filesize} > {AADR_ANNO_MAX_BYTES}"
            )
    for anno_file in resolution.anno_files:
        if (
            not isinstance(anno_file.md5, str)
            or re.fullmatch(r"[0-9a-fA-F]{32}", anno_file.md5) is None
        ):
            raise ValueError("AADR download requires a valid source MD5")
        if size_evidence and anno_file.selected_entry_json is None:
            raise ValueError("AADR size evidence requires selected metadata")
    downloaded_files = [
        version_dir / file.dataset_name / file.filename
        for file in resolution.anno_files
    ]
    manifest_path = version_dir / "release_manifest.json"
    manifest = _release_manifest_payload(
        manifest_path,
        version=version,
        resolution=resolution,
        downloaded_files=downloaded_files,
        include_access_evidence=access_evidence,
    )
    names = {path.relative_to(version_dir).as_posix() for path in downloaded_files}

    if (
        len(
            json.dumps(manifest, indent=2, ensure_ascii=False, allow_nan=False).encode(
                "utf-8"
            )
        )
        > MANIFEST_MAX_BYTES
    ):
        raise ValueError("AADR release manifest exceeds its operational byte ceiling")

    def build(writer: OwnedTreeWriter, control: ManifestOutput) -> None:
        sizes = []
        for anno_file in resolution.anno_files:
            payload = fetch_binary_fn(
                AADR_DOWNLOAD_URL_TEMPLATE.format(file_id=anno_file.file_id),
                headers=REQUEST_HEADERS,
                insecure=False,
                max_bytes=(
                    max(1, anno_file.filesize)
                    if anno_file.filesize is not None
                    else BINARY_MAX_BYTES
                ),
            )
            validate_downloaded_anno_payload(anno_file, payload)
            if size_evidence:
                assert anno_file.selected_entry_json is not None
                entry = json.loads(anno_file.selected_entry_json)["dataFile"]
                state = (
                    "absent"
                    if "filesize" not in entry
                    else "null"
                    if entry["filesize"] is None
                    else "declared"
                )
                if state == "declared" and len(payload) != entry["filesize"]:
                    raise ValueError("Downloaded AADR source-declared size differs")
                sizes.append({"source_status": state, "observed_bytes": len(payload)})
            if len(payload) > (
                anno_file.filesize
                if anno_file.filesize is not None
                else BINARY_MAX_BYTES
            ):
                raise ValueError(
                    "Downloaded AADR payload exceeds its operational bound"
                )
            writer.write_bytes(
                anno_file.dataset_name + "/" + anno_file.filename, payload
            )
        if size_evidence:
            manifest["size_evidence_schema"] = SIZE_EVIDENCE_SCHEMA
            rows = manifest["anno_files"]
            assert isinstance(rows, list)
            for row, size in zip(rows, sizes, strict=True):
                row["size_evidence"] = size
            validate_access_evidence(manifest)
        raw = control.capture(write_json_fn, deepcopy(manifest))
        writer.write_bytes("release_manifest.json", raw)

    def validate(root: Path) -> None:
        release_namespace(root, names, AADR_ANNO_MAX_BYTES)
        with BoundedInputTree(
            root,
            max_bytes=AADR_ANNO_MAX_BYTES * len(names) + MANIFEST_MAX_BYTES,
            max_files=len(names) + 1,
            member_limits={"release_manifest.json": MANIFEST_MAX_BYTES},
        ) as tree:
            for index, anno_file in enumerate(resolution.anno_files):
                raw = tree.read(
                    root / anno_file.dataset_name / anno_file.filename,
                    max_bytes=(
                        anno_file.filesize
                        if anno_file.filesize is not None
                        else BINARY_MAX_BYTES
                    ),
                )
                validate_downloaded_anno_payload(anno_file, raw)
                if size_evidence:
                    rows = manifest["anno_files"]
                    assert isinstance(rows, list)
                    if len(raw) != rows[index]["size_evidence"]["observed_bytes"]:
                        raise ValueError("AADR staged observed size differs")
            actual = json_document(
                tree.read(root / "release_manifest.json", max_bytes=MANIFEST_MAX_BYTES)
            )
            if json.dumps(actual, sort_keys=True, allow_nan=False) != json.dumps(
                manifest, sort_keys=True, allow_nan=False
            ):
                raise ValueError(
                    "AADR release manifest differs from selected source metadata"
                )
            tree.validate()

    publish_release(
        output_root,
        version,
        names=names,
        max_asset_bytes=AADR_ANNO_MAX_BYTES,
        build=build,
        validate=validate,
        access_schema=ACCESS_EVIDENCE_SCHEMA if access_evidence else None,
        size_schema=SIZE_EVIDENCE_SCHEMA if size_evidence else None,
    )

    return AadrAnnoDownloadReport(
        version=version,
        version_dir=version_dir,
        downloaded_files=tuple(downloaded_files),
        manifest_path=manifest_path,
    )


def validate_downloaded_anno_payload(anno_file: AadrAnnoFile, payload: bytes) -> None:
    """Verify one downloaded AADR payload against the release metadata."""
    if anno_file.filesize is not None and len(payload) != anno_file.filesize:
        raise ValueError(
            f"Downloaded AADR file size mismatch for {anno_file.filename}: expected {anno_file.filesize}, got {len(payload)}"
        )
    if (
        not isinstance(anno_file.md5, str)
        or re.fullmatch(r"[0-9a-fA-F]{32}", anno_file.md5) is None
    ):
        raise ValueError("AADR download requires a valid source MD5")
    digest = hashlib.md5(payload, usedforsecurity=False).hexdigest()
    if digest != anno_file.md5.casefold():
        raise ValueError(
            f"Downloaded AADR checksum mismatch for {anno_file.filename}: expected {anno_file.md5}, got {digest}"
        )


def write_release_manifest(
    path: Path,
    *,
    version: str,
    resolution: AadrReleaseResolution,
    downloaded_files: list[Path],
    write_json_fn: Callable[[Path, object], None],
) -> None:
    """Persist the upstream Dataverse release metadata for one downloaded AADR version."""
    write_json_fn(
        path,
        _release_manifest_payload(
            path,
            version=version,
            resolution=resolution,
            downloaded_files=downloaded_files,
        ),
    )


def _release_manifest_payload(
    path: Path,
    *,
    version: str,
    resolution: AadrReleaseResolution,
    downloaded_files: list[Path],
    include_access_evidence: bool = False,
) -> dict[str, object]:
    dataset_version = resolution.dataset_version
    manifest: dict[str, object] = {
        "source": "AADR",
        "persistent_id": AADR_DATAVERSE_PERSISTENT_ID,
        "requested_version": version,
        "dataverse_version_number": dataset_version.get("versionNumber"),
        "dataverse_version_minor_number": dataset_version.get("versionMinorNumber"),
        "release_time": dataset_version.get("releaseTime"),
        "last_update_time": dataset_version.get("lastUpdateTime"),
        "downloaded_files": [
            str(file.relative_to(path.parent)) for file in downloaded_files
        ],
        "anno_files": [
            {
                "dataset_name": file.dataset_name,
                "filename": file.filename,
                "file_id": file.file_id,
                "md5": file.md5,
                "filesize": file.filesize,
            }
            for file in resolution.anno_files
        ],
    }
    if include_access_evidence:
        rows = manifest["anno_files"]
        assert isinstance(rows, list)
        manifest["access_evidence_schema"] = ACCESS_EVIDENCE_SCHEMA
        for row, file in zip(rows, resolution.anno_files, strict=True):
            if file.selected_entry_json is None:
                raise ValueError(
                    "AADR access evidence selected-entry snapshot is missing"
                )
            row["access_evidence"] = build_access_evidence(file.selected_entry_json)
        validate_access_evidence(manifest)
    return manifest


__all__ = [
    "download_aadr_anno_files",
    "validate_downloaded_anno_payload",
    "write_release_manifest",
]
