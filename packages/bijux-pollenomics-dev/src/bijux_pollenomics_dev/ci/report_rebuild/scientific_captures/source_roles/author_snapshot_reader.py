"""Bind the bounded author snapshot reader to its retained optimizer source."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
import stat

from ...contracts import JsonObject, ReportRebuildError
from ...ownership import _regular_confined_file
from ...retained_source import SourceCapsule

SOURCE = (
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/ci/"
    "report_rebuild/author_snapshot.py"
)
_HISTORICAL_BYTES = 5902
HISTORICAL = {
    "bytes": _HISTORICAL_BYTES,
    "sha256": "4f2dc88b65c83ea20c52e73d7f42c35877257a5e0cd9681ff21839a67c8cb4cd",
}
CAPTURE = "data/method-certification/author-optimizer-diagnostic-source-capture"
CAPTURE_SHA256 = "f865795aac7585e56c4cf44faac84496d339e1c176fc6ee111cba3cbc9b4ce93"
LOGICAL = "executions/optimizer-diagnostics/first-party-inputs/" + SOURCE

_REPLACEMENTS = (
    (
        b'\n\ndef _unchanged_file(path: Path, payload: bytes, label: str) -> None:\n    with _regular_path(path).open("rb") as stream:\n        current = stream.read(len(payload) + 1)\n    if current != payload:\n        raise ReportRebuildError(f"author snapshot {label} changed during validation")\n\n\n',
        b'\n\ndef _unchanged_file(path: Path, payload: bytes, label: str) -> None:\n    if _regular_path(path).read_bytes() != payload:\n        raise ReportRebuildError(f"author snapshot {label} changed during validation")\n\n\n',
    ),
    (
        b'    if relative.startswith("external/"):\n        raise ReportRebuildError("source descriptor overlaps external input namespace")\n    descriptor_file = _regular_path(repository / relative)\n    descriptor_size = descriptor_file.stat().st_size\n    with descriptor_file.open("rb") as stream:\n        descriptor_payload = stream.read(descriptor_size + 1)\n    if len(descriptor_payload) != descriptor_size:\n        raise ReportRebuildError("author snapshot descriptor changed before parsing")\n    descriptor = _object(descriptor_payload)\n    if frozenset(descriptor) != FIELDS or descriptor["schema_version"] != SCHEMA:\n        raise ReportRebuildError("author snapshot descriptor schema or fields differ")\n',
        b'    if relative.startswith("external/"):\n        raise ReportRebuildError("source descriptor overlaps external input namespace")\n    descriptor_file = _regular_path(repository / relative)\n    descriptor_payload = descriptor_file.read_bytes()\n    descriptor = _object(descriptor_payload)\n    if frozenset(descriptor) != FIELDS or descriptor["schema_version"] != SCHEMA:\n        raise ReportRebuildError("author snapshot descriptor schema or fields differ")\n',
    ),
    (
        b'    if not 1 <= manifest_spec["size"] <= 8 * 1024 * 1024:\n        raise ReportRebuildError("author snapshot manifest size exceeds limits")\n    manifest_file = _checked_file(directory, manifest_spec)\n    with manifest_file.open("rb") as stream:\n        manifest_payload = stream.read(manifest_spec["size"] + 1)\n    if (\n        len(manifest_payload) != manifest_spec["size"]\n        or hashlib.sha256(manifest_payload).hexdigest() != manifest_spec["sha256"]\n',
        b'    if not 1 <= manifest_spec["size"] <= 8 * 1024 * 1024:\n        raise ReportRebuildError("author snapshot manifest size exceeds limits")\n    manifest_file = _checked_file(directory, manifest_spec)\n    manifest_payload = manifest_file.read_bytes()\n    if (\n        len(manifest_payload) != manifest_spec["size"]\n        or hashlib.sha256(manifest_payload).hexdigest() != manifest_spec["sha256"]\n',
    ),
)


def author_snapshot_reader_matches(captured: bytes, current: bytes) -> bool:
    """Reconstruct all captured bytes from the exact reviewed replacements."""
    if (
        len(captured) != HISTORICAL["bytes"]
        or hashlib.sha256(captured).hexdigest() != HISTORICAL["sha256"]
    ):
        return False
    for new, old in _REPLACEMENTS:
        if current.count(new) != 1:
            return False
        current = current.replace(new, old, 1)
    return current == captured


_FIELDS = (
    "st_dev",
    "st_ino",
    "st_mode",
    "st_nlink",
    "st_size",
    "st_mtime_ns",
    "st_ctime_ns",
)
_MAX_BYTES = 6282


def _bounded_current(repository: Path) -> tuple[bytes, os.stat_result]:
    """Read at most the exact candidate length plus a sentinel from a stable file."""
    path = _regular_confined_file(repository, SOURCE, "current author snapshot reader")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(path, flags)
        try:
            before = os.fstat(fd)
            attached = path.lstat()
            if (
                not stat.S_ISREG(before.st_mode)
                or before.st_nlink != 1
                or any(getattr(before, f) != getattr(attached, f) for f in _FIELDS)
                or before.st_size > _MAX_BYTES
            ):
                raise ReportRebuildError(
                    "Author snapshot reader is not a bounded attached regular file"
                )
            chunks: list[bytes] = []
            remaining = _MAX_BYTES + 1
            while remaining:
                block = os.read(fd, remaining)
                if not block:
                    break
                chunks.append(block)
                remaining -= len(block)
            after = os.fstat(fd)
            attached_after = path.lstat()
            if (
                any(
                    getattr(before, f) != getattr(other, f)
                    for other in (after, attached_after)
                    for f in _FIELDS
                )
                or not remaining
            ):
                raise ReportRebuildError(
                    "Author snapshot reader changed during bounded read"
                )
            return b"".join(chunks), before
        finally:
            os.close(fd)
    except OSError as exc:
        raise ReportRebuildError("Cannot read author snapshot reader safely") from exc


def validated_author_snapshot_reader(
    repository: Path, historical: JsonObject, logical: str, source_buffer: SourceCapsule
) -> JsonObject | None:
    """Qualify only the optimizer capture's historical source and exact change."""
    current, before = _bounded_current(repository)
    if (
        len(current) == historical["bytes"]
        and hashlib.sha256(current).hexdigest() == historical["sha256"]
    ):
        return None
    if (
        repository != repository.resolve()
        or source_buffer.repository != repository
        or source_buffer.prefix != CAPTURE
        or source_buffer.descriptor.capture.get("sha256") != CAPTURE_SHA256
        or historical != {"path": SOURCE, **HISTORICAL}
        or logical != LOGICAL
        or logical not in source_buffer.detached
        or source_buffer.descriptor.members.get(logical) != HISTORICAL
        or [
            path
            for group in source_buffer.descriptor.groups
            for original, path in group["resolved_paths"]
            if original == logical
        ]
        != [SOURCE]
    ):
        raise ReportRebuildError("Author snapshot reader capture binding differs")
    source_buffer.fresh()
    captured = source_buffer.read_source(logical)
    if not author_snapshot_reader_matches(captured, current):
        raise ReportRebuildError("Author snapshot reader differs beyond its size bound")
    source_buffer.fresh()
    again, after = _bounded_current(repository)
    if (
        any(getattr(before, f) != getattr(after, f) for f in _FIELDS)
        or again != current
    ):
        raise ReportRebuildError("Author snapshot reader changed during correspondence")
    return {
        "path": SOURCE,
        "classification": "bounded_author_snapshot_reader",
        "original_member": logical,
        "original_bytes": HISTORICAL["bytes"],
        "original_sha256": HISTORICAL["sha256"],
        "whole_old_module_reconstructed": True,
        "all_other_old_source_bytes_exact": True,
        "current_regular_single_link_and_stable": True,
        "historical_native_execution_claimed": False,
    }
