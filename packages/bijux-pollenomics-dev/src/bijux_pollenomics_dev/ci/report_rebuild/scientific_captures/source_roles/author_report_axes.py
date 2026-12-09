"""Bind the author report ring-axis guard to its retained optimizer source."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
import stat

from ...contracts import JsonObject, ReportRebuildError
from ...ownership import _regular_confined_file
from ...retained_source import SourceCapsule

SOURCE = (
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/"
    "essd_reproduction/author_lra_report.py"
)
_HISTORICAL_BYTES = 11534
HISTORICAL = {
    "bytes": _HISTORICAL_BYTES,
    "sha256": "46c315f759e51e1f65870ba781c6207eccd943c9f48d9dd0f0a93459b01c62d4",
}
CAPTURE = "data/method-certification/author-optimizer-diagnostic-source-capture"
CAPTURE_SHA256 = "f865795aac7585e56c4cf44faac84496d339e1c176fc6ee111cba3cbc9b4ce93"
LOGICAL = "executions/optimizer-diagnostics/first-party-inputs/" + SOURCE

_REPLACEMENTS = (
    (
        b'\n\ndef _require_matching_ring_counts(kreg: int, kloc: int, cover: int) -> None:\n    """Refuse a missing or extra ring in any paired numerical table."""\n    if not kreg == kloc == cover:\n        raise ValueError("Author analytical numerical axes changed")\n',
        b"",
    ),
    (
        b'        if len(regional) != 1:\n            raise ValueError("Author analytical numerical axes changed")\n        _require_matching_ring_counts(len(kreg), len(kloc), len(rows))\n',
        b'        if len(regional) != 1 or len(kreg) != len(kloc) != len(rows):\n            raise ValueError("Author analytical numerical axes changed")\n',
    ),
)


def author_report_axes_matches(captured: bytes, current: bytes) -> bool:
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
_MAX_BYTES = 11820


def _bounded_current(repository: Path) -> tuple[bytes, os.stat_result]:
    """Read at most the exact candidate length plus a sentinel from a stable file."""
    path = _regular_confined_file(
        repository, SOURCE, "current author report ring-axis source"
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
                    "Author report source is not a bounded attached regular file"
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
                    "Author report source changed during bounded read"
                )
            return b"".join(chunks), before
        finally:
            os.close(fd)
    except OSError as exc:
        raise ReportRebuildError(
            "Cannot read author report ring-axis source safely"
        ) from exc


def validated_author_report_axes(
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
        raise ReportRebuildError("Author report source capture binding differs")
    source_buffer.fresh()
    captured = source_buffer.read_source(logical)
    if not author_report_axes_matches(captured, current):
        raise ReportRebuildError(
            "Author report source differs beyond the ring-axis guard"
        )
    source_buffer.fresh()
    again, after = _bounded_current(repository)
    if (
        any(getattr(before, f) != getattr(after, f) for f in _FIELDS)
        or again != current
    ):
        raise ReportRebuildError("Author report source changed during correspondence")
    return {
        "path": SOURCE,
        "classification": "author_report_ring_axis_guard",
        "original_member": logical,
        "original_bytes": HISTORICAL["bytes"],
        "original_sha256": HISTORICAL["sha256"],
        "whole_old_module_reconstructed": True,
        "all_other_old_source_bytes_exact": True,
        "current_regular_single_link_and_stable": True,
        "historical_native_execution_claimed": False,
        "malformed_input_behavior_equivalent": False,
    }
