"""Bind the bounded two grid descriptor reader to its retained optimizer source."""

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
    "report_rebuild/landclim_two_grid_packet.py"
)
_HISTORICAL_BYTES = 4692
HISTORICAL = {
    "bytes": _HISTORICAL_BYTES,
    "sha256": "b19c74d014be62c5dd60a0e1c39dda39d0c13a16e61230a21343878bce6b0ab8",
}
CAPTURE = "data/method-certification/author-optimizer-diagnostic-source-capture"
CAPTURE_SHA256 = "f865795aac7585e56c4cf44faac84496d339e1c176fc6ee111cba3cbc9b4ce93"
LOGICAL = "executions/optimizer-diagnostics/first-party-inputs/" + SOURCE

_REPLACEMENTS = (
    (
        b'    repository = _regular_path(repository, directory=True)\n    relative = require_relative_path(descriptor_path.as_posix(), "two-grid descriptor")\n    descriptor_file = _regular_path(repository / relative)\n    descriptor_size = descriptor_file.stat().st_size\n    with descriptor_file.open("rb") as stream:\n        payload = stream.read(descriptor_size + 1)\n    if len(payload) != descriptor_size:\n        raise ReportRebuildError("two-grid packet descriptor changed")\n    descriptor = _object(payload)\n    if (\n        frozenset(descriptor) != FIELDS\n',
        b'    repository = _regular_path(repository, directory=True)\n    relative = require_relative_path(descriptor_path.as_posix(), "two-grid descriptor")\n    descriptor_file = _regular_path(repository / relative)\n    payload = descriptor_file.read_bytes()\n    descriptor = _object(payload)\n    if (\n        frozenset(descriptor) != FIELDS\n',
    ),
    (
        b'    ):\n        raise ReportRebuildError("two-grid packet scope or schema differs")\n    author_file = _regular_path(repository / AUTHOR_DESCRIPTOR)\n    author_size = author_file.stat().st_size\n    with author_file.open("rb") as stream:\n        author_payload = stream.read(author_size + 1)\n    if (\n        len(author_payload) != author_size\n        or hashlib.sha256(author_payload).hexdigest() != AUTHOR_DESCRIPTOR_SHA256\n    ):\n        raise ReportRebuildError("two-grid author descriptor identity differs")\n    author = validated_author_snapshot(repository, source_root, AUTHOR_DESCRIPTOR)\n    root = _regular_path(source_root, directory=True)\n',
        b'    ):\n        raise ReportRebuildError("two-grid packet scope or schema differs")\n    author_file = _regular_path(repository / AUTHOR_DESCRIPTOR)\n    if hashlib.sha256(author_file.read_bytes()).hexdigest() != AUTHOR_DESCRIPTOR_SHA256:\n        raise ReportRebuildError("two-grid author descriptor identity differs")\n    author = validated_author_snapshot(repository, source_root, AUTHOR_DESCRIPTOR)\n    root = _regular_path(source_root, directory=True)\n',
    ),
    (
        b'        )\n    for spec in specs:\n        _checked_file(directory, spec)\n    with descriptor_file.open("rb") as stream:\n        current = stream.read(len(payload) + 1)\n    if current != payload:\n        raise ReportRebuildError("two-grid packet descriptor changed")\n    return QualifiedReportSources(root, inputs, hashlib.sha256(payload).hexdigest())\n',
        b'        )\n    for spec in specs:\n        _checked_file(directory, spec)\n    if descriptor_file.read_bytes() != payload:\n        raise ReportRebuildError("two-grid packet descriptor changed")\n    return QualifiedReportSources(root, inputs, hashlib.sha256(payload).hexdigest())\n',
    ),
)


def two_grid_descriptor_reader_matches(captured: bytes, current: bytes) -> bool:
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
_MAX_BYTES = 5179


def _bounded_current(repository: Path) -> tuple[bytes, os.stat_result]:
    """Read at most the exact candidate length plus a sentinel from a stable file."""
    path = _regular_confined_file(
        repository, SOURCE, "current two grid descriptor reader"
    )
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
                    "Two grid descriptor reader is not a bounded attached regular file"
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
                    "Two grid descriptor reader changed during bounded read"
                )
            return b"".join(chunks), before
        finally:
            os.close(fd)
    except OSError as exc:
        raise ReportRebuildError(
            "Cannot read two grid descriptor reader safely"
        ) from exc


def validated_two_grid_descriptor_reader(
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
        raise ReportRebuildError("Two grid descriptor reader capture binding differs")
    source_buffer.fresh()
    captured = source_buffer.read_source(logical)
    if not two_grid_descriptor_reader_matches(captured, current):
        raise ReportRebuildError(
            "Two grid descriptor reader differs beyond its size bound"
        )
    source_buffer.fresh()
    again, after = _bounded_current(repository)
    if (
        any(getattr(before, f) != getattr(after, f) for f in _FIELDS)
        or again != current
    ):
        raise ReportRebuildError(
            "Two grid descriptor reader changed during correspondence"
        )
    return {
        "path": SOURCE,
        "classification": "bounded_two_grid_descriptor_reader",
        "original_member": logical,
        "original_bytes": HISTORICAL["bytes"],
        "original_sha256": HISTORICAL["sha256"],
        "whole_old_module_reconstructed": True,
        "all_other_old_source_bytes_exact": True,
        "current_regular_single_link_and_stable": True,
        "historical_native_execution_claimed": False,
    }
