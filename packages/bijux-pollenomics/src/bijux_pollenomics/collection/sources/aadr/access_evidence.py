"""Validate bounded selected-entry access evidence in release manifests."""

from __future__ import annotations

from collections.abc import Mapping
import hashlib
import json
import re

from .decoding import decode_aadr_json

LEGACY_ACCESS_EVIDENCE_SCHEMA = "aadr-selected-file-access-v1"
ACCESS_EVIDENCE_SCHEMA = "aadr-selected-file-access-v2"
SIZE_EVIDENCE_SCHEMA = "aadr-selected-file-size-v1"


def canonical_entry(value: object) -> str:
    """Canonicalize a selected parsed JSON entry, not original response bytes."""
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def access_evidence(snapshot: str) -> dict[str, object]:
    entry = decode_aadr_json(snapshot, label="selected entry")
    status = (
        "explicit_false"
        if isinstance(entry, dict) and entry.get("restricted") is False
        else "unknown"
    )
    return {
        "selected_entry": entry,
        "snapshot_sha256": hashlib.sha256(snapshot.encode("utf-8")).hexdigest(),
        "status": status,
    }


def validate_access_evidence(manifest: Mapping[str, object]) -> None:
    """Require internally consistent selected-entry evidence for a known schema."""
    schema = manifest.get("access_evidence_schema")
    rows = manifest.get("anno_files")
    if not isinstance(rows, list):
        raise ValueError("AADR access evidence requires anno_files")
    if schema is None:
        if "access_evidence_schema" in manifest or any(
            isinstance(row, dict) and "access_evidence" in row for row in rows
        ):
            raise ValueError("AADR access evidence requires a known schema")
        _validate_size_evidence(manifest, rows)
        return
    if schema not in (ACCESS_EVIDENCE_SCHEMA, LEGACY_ACCESS_EVIDENCE_SCHEMA):
        raise ValueError("Unknown AADR access evidence schema")
    from .resolution import dataset_directory_name, is_requested_anno_filename

    version = manifest.get("requested_version")
    if not isinstance(version, str):
        raise ValueError("AADR access evidence requires a release version")
    identities: set[int] = set()
    for row in rows:
        if not isinstance(row, dict) or not isinstance(
            row.get("access_evidence"), dict
        ):
            raise ValueError("AADR access evidence missing selected entry")
        evidence = row["access_evidence"]
        entry = evidence.get("selected_entry")
        if not isinstance(entry, dict) or not isinstance(entry.get("dataFile"), dict):
            raise ValueError("AADR access evidence selected entry is invalid")
        data_file = entry["dataFile"]
        raw_id = data_file.get("id")
        if isinstance(raw_id, str) and raw_id.isascii() and raw_id.isdecimal():
            raw_id = int(raw_id)
        if (
            type(raw_id) is not int
            or raw_id <= 0
            or type(row.get("file_id")) is not int
            or raw_id != row["file_id"]
            or data_file.get("filename") != row.get("filename")
        ):
            raise ValueError("AADR access evidence identity mismatch")
        filename = data_file.get("filename")
        if (
            raw_id in identities
            or not isinstance(filename, str)
            or filename != filename.strip()
            or not is_requested_anno_filename(filename=filename, version=version)
            or row.get("dataset_name") != dataset_directory_name(filename)
        ):
            raise ValueError("AADR access evidence identity mismatch")
        identities.add(raw_id)
        source_size = data_file.get("filesize")
        if source_size is None and schema == LEGACY_ACCESS_EVIDENCE_SCHEMA:
            source_size = 0
        source_md5 = data_file.get("md5")
        if schema == LEGACY_ACCESS_EVIDENCE_SCHEMA:
            source_md5 = str(data_file.get("md5", "")).strip()
        elif isinstance(source_md5, str):
            source_md5 = source_md5.strip()
        elif source_md5 is not None:
            raise ValueError("AADR access evidence file metadata mismatch")
        if (
            "filesize" not in row
            or "md5" not in row
            or (
                source_size is not None
                and (type(source_size) is not int or source_size < 0)
            )
            or (
                row.get("filesize") is not None and type(row.get("filesize")) is not int
            )
            or row["filesize"] != source_size
            or row.get("md5") != source_md5
        ):
            raise ValueError("AADR access evidence file metadata mismatch")
        if "restricted" in entry and entry["restricted"] is not False:
            raise ValueError("AADR access evidence is restricted or malformed")
        status = "explicit_false" if "restricted" in entry else "unknown"
        try:
            digest = hashlib.sha256(canonical_entry(entry).encode("utf-8")).hexdigest()
        except (TypeError, ValueError) as error:
            raise ValueError("AADR access evidence snapshot is invalid") from error
        if (
            evidence.get("status") != status
            or evidence.get("snapshot_sha256") != digest
        ):
            raise ValueError("AADR access evidence status or snapshot mismatch")
    _validate_size_evidence(manifest, rows)


def _validate_size_evidence(manifest: Mapping[str, object], rows: list[object]) -> None:
    schema = manifest.get("size_evidence_schema")
    if schema is None:
        if "size_evidence_schema" in manifest or any(
            isinstance(row, dict) and "size_evidence" in row for row in rows
        ):
            raise ValueError("AADR size evidence requires a known schema")
        return
    if schema != SIZE_EVIDENCE_SCHEMA or manifest.get("access_evidence_schema") not in (
        ACCESS_EVIDENCE_SCHEMA,
        LEGACY_ACCESS_EVIDENCE_SCHEMA,
    ):
        raise ValueError("AADR size evidence requires the known access schema")
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("size_evidence"), dict):
            raise ValueError("AADR size evidence is missing")
        size = row["size_evidence"]
        access = row.get("access_evidence")
        if not isinstance(access, dict) or not isinstance(
            access.get("selected_entry"), dict
        ):
            raise ValueError("AADR size evidence requires a selected entry")
        entry = access["selected_entry"].get("dataFile")
        if not isinstance(entry, dict):
            raise ValueError("AADR size evidence selected entry is invalid")
        state = (
            "absent"
            if "filesize" not in entry
            else "null"
            if entry["filesize"] is None
            else "declared"
        )
        observed = size.get("observed_bytes")
        md5 = row.get("md5")
        if (
            set(size) != {"source_status", "observed_bytes"}
            or size.get("source_status") != state
            or type(observed) is not int
            or observed < 0
            or not isinstance(md5, str)
            or re.fullmatch(r"[0-9a-fA-F]{32}", md5) is None
            or (state == "declared" and observed != entry["filesize"])
        ):
            raise ValueError(
                "AADR size evidence differs from the selected entry or observed bytes"
            )
