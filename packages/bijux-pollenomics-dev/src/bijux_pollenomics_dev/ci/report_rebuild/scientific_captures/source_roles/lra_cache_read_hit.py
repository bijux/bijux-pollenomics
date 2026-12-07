"""Bind the bounded read-only cache hit to its retained optimizer source."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
import stat

from ...contracts import JsonObject, ReportRebuildError
from ...ownership import _regular_confined_file
from ...retained_source import SourceCapsule

SOURCE = (
    "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra/execution/cache.py"
)
_HISTORICAL_BYTES = 3629
HISTORICAL = {
    "bytes": _HISTORICAL_BYTES,
    "sha256": "36c2a7da86223104aff6d27581601201627981a47a2e58935d1663316715bc68",
}
CAPTURE = "data/method-certification/author-optimizer-diagnostic-source-capture"
CAPTURE_SHA256 = "f865795aac7585e56c4cf44faac84496d339e1c176fc6ee111cba3cbc9b4ce93"
LOGICAL = "executions/optimizer-diagnostics/first-party-inputs/" + SOURCE

_REPLACEMENTS = (
    (
        b'\n\ndef _verified_product(\n    destination: Path, lookup: Mapping[str, object], key: str\n) -> LRAProduct:\n    verified = read_lra_product(destination)\n    scientific = verified.manifest()["scientific_identity"]\n    if any(\n        scientific.get(field) != value\n        for field, value in lookup.items()\n        if field != "schema_version"\n    ):\n        raise LRARefusal("lra_cache_identity_mismatch", key)\n    return verified.product\n',
        b"",
    ),
    (
        b'    cache_root = cache_root.absolute()\n    destination = cache_root / key\n    reservation = cache_root / f".{key}.cache.lock"\n    if destination.exists() or destination.is_symlink():\n        if reservation.exists() or reservation.is_symlink():\n            raise LRARefusal("lra_cache_busy", key)\n        product = _verified_product(destination, lookup, key)\n        validate_request(request.payload(), input_root=input_root)\n        verify_code_identity(binding, identity)\n        if reservation.exists() or reservation.is_symlink():\n            raise LRARefusal("lra_cache_busy", key)\n        return CachedLRAProduct(product, key, True)\n    cache_root.mkdir(parents=True, exist_ok=True)\n',
        b'    cache_root = cache_root.absolute()\n    cache_root.mkdir(parents=True, exist_ok=True)\n    destination = cache_root / key\n    reservation = cache_root / f".{key}.cache.lock"\n',
    ),
    (
        b"        if hit:\n            product = _verified_product(destination, lookup, key)\n",
        b'        if hit:\n            verified = read_lra_product(destination)\n            manifest = verified.manifest()\n            scientific = manifest["scientific_identity"]\n            if any(\n                scientific.get(field) != value\n                for field, value in lookup.items()\n                if field != "schema_version"\n            ):\n                raise LRARefusal("lra_cache_identity_mismatch", key)\n            product = verified.product\n',
    ),
)


def lra_cache_read_hit_matches(captured: bytes, current: bytes) -> bool:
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
_MAX_BYTES = 4204


def _bounded_current(repository: Path) -> tuple[bytes, os.stat_result]:
    """Read at most the exact candidate length plus a sentinel from a stable file."""
    path = _regular_confined_file(repository, SOURCE, "current LRA cache reader")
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
                    "LRA cache reader is not a bounded attached regular file"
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
                raise ReportRebuildError("LRA cache reader changed during bounded read")
            return b"".join(chunks), before
        finally:
            os.close(fd)
    except OSError as exc:
        raise ReportRebuildError("Cannot read LRA cache reader safely") from exc


def validated_lra_cache_read_hit(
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
        raise ReportRebuildError("LRA cache reader capture binding differs")
    source_buffer.fresh()
    captured = source_buffer.read_source(logical)
    if not lra_cache_read_hit_matches(captured, current):
        raise ReportRebuildError("LRA cache reader differs beyond its read-only hit")
    source_buffer.fresh()
    again, after = _bounded_current(repository)
    if (
        any(getattr(before, f) != getattr(after, f) for f in _FIELDS)
        or again != current
    ):
        raise ReportRebuildError("LRA cache reader changed during correspondence")
    return {
        "path": SOURCE,
        "classification": "read_only_lra_cache_hit",
        "original_member": logical,
        "original_bytes": HISTORICAL["bytes"],
        "original_sha256": HISTORICAL["sha256"],
        "whole_old_module_reconstructed": True,
        "all_other_old_source_bytes_exact": True,
        "current_regular_single_link_and_stable": True,
        "historical_native_execution_claimed": False,
    }
