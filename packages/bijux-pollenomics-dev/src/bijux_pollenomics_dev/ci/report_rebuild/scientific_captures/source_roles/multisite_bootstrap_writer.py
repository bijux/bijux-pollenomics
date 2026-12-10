"""Bind the Multisite bootstrap writer binding to its retained optimizer source."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
import stat

from ...contracts import JsonObject, ReportRebuildError
from ...ownership import _regular_confined_file
from ...retained_source import SourceCapsule

SOURCE = (
    "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/outputs/publication.py"
)
_HISTORICAL_BYTES = 7402
HISTORICAL = {
    "bytes": _HISTORICAL_BYTES,
    "sha256": "74a15a49d4cddc9e526160274a6561b767a6d457641403dd12ca417756b63e8b",
}
CAPTURES: dict[str, tuple[str, tuple[str, ...]]] = {
    "data/method-certification/author-optimizer-diagnostic-source-capture": (
        "f865795aac7585e56c4cf44faac84496d339e1c176fc6ee111cba3cbc9b4ce93",
        ("optimizer-diagnostics",),
    ),
    "data/method-certification/author-native-comparison-source-capture": (
        "b5c8e7cb4a1f7a12b99b8d79c9230d0d2b1ba1f7e52cda6ab2afe31622cb95d0",
        ("native-comparison",),
    ),
    "data/method-certification/author-site-evaluation-source-capture": (
        "76617093d6c0802273453bd9c4cdc68d2486e04baa146c4893ae7e441a090f7b",
        ("holdout", "profile", "uncertainty"),
    ),
}

_REPLACEMENTS = (
    (
        b"from bijux_pollenomics_lra.models.validation import _reject_masked_values\n",
        b"",
    ),
    (b"MAX_BOOTSTRAP_INDEX_ENTRIES = 1_000_000\n\n", b""),
    (
        b'def _bootstrap_snapshot(result: MultisiteRevealsResult) -> dict[str, np.ndarray]:\n    """Own the bounded index matrices and bind them to the recorded input identity."""\n    availability = result.availability.to_numpy()\n    if availability.dtype != bool:\n        raise ValueError("Bootstrap availability must contain boolean support")\n    eligible = {\n        name: np.flatnonzero(availability[position])\n        for position, name in enumerate(result.bin_ids)\n        if np.count_nonzero(availability[position]) > 1\n    }\n    if len(result.bootstrap_indices) > len(result.bin_ids):\n        raise ValueError("Bootstrap indices must match supported bins")\n    entries = list(result.bootstrap_indices.items())\n    if {name for name, _ in entries} != set(eligible):\n        raise ValueError("Bootstrap indices must match supported bins")\n    total = 0\n    for name, values in entries:\n        if (\n            not isinstance(values, np.ndarray)\n            or values.dtype.kind not in "iu"\n            or values.shape != (1000, len(eligible[name]))\n        ):\n            raise ValueError("Bootstrap indices have invalid axes or type")\n        total += values.size\n    if total > MAX_BOOTSTRAP_INDEX_ENTRIES:\n        raise ValueError("Bootstrap indices exceed the snapshot resource limit")\n    snapshot = {}\n    for name, values in entries:\n        captured = (\n            np.ma.array(values, copy=True) if np.ma.isMaskedArray(values) else values\n        )\n        _reject_masked_values(captured, "bootstrap indices")\n        snapshot[name] = np.array(captured, copy=True)\n    if sha256_object(snapshot) != result.manifest.inputs.get("bootstrap_indices"):\n        raise ValueError("bootstrap indices differ from the scientific manifest")\n    if any(\n        not np.isin(values, eligible[name]).all() for name, values in snapshot.items()\n    ):\n        raise ValueError("Bootstrap indices reference unavailable sites")\n    return snapshot\n\n\n',
        b"",
    ),
    (
        b"def _validated_draw_bins(\n    result: MultisiteRevealsResult,\n    bootstrap_indices: dict[str, np.ndarray],\n)",
        b"def _validated_draw_bins(\n    result: MultisiteRevealsResult,\n)",
    ),
    (
        b"if set(result.regional_cover_draws) != set(bootstrap_indices):",
        b"if set(result.regional_cover_draws) != set(result.bootstrap_indices):",
    ),
    (
        b"    draw_bins: list[tuple[int, str, np.ndarray]],\n    bootstrap_indices: dict[str, np.ndarray],\n",
        b"    draw_bins: list[tuple[int, str, np.ndarray]],\n",
    ),
    (
        b"            {name: values.tolist() for name, values in bootstrap_indices.items()},\n",
        b"            {\n                name: values.tolist()\n                for name, values in result.bootstrap_indices.items()\n            },\n",
    ),
    (
        b"    bootstrap_indices = _bootstrap_snapshot(result)\n    draw_bins = _validated_draw_bins(result, bootstrap_indices)\n",
        b"    draw_bins = _validated_draw_bins(result)\n",
    ),
    (
        b"        _write_multisite_files(result, staged, draw_bins, bootstrap_indices)\n",
        b"        _write_multisite_files(result, staged, draw_bins)\n",
    ),
)


def multisite_bootstrap_writer_matches(captured: bytes, current: bytes) -> bool:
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
_MAX_BYTES = 9576


def _bounded_current(repository: Path) -> tuple[bytes, os.stat_result]:
    """Read at most the exact candidate length plus a sentinel from a stable file."""
    path = _regular_confined_file(
        repository, SOURCE, "current Multisite bootstrap writer source"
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
                    "Multisite bootstrap writer source is not a bounded attached regular file"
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
                    "Multisite bootstrap writer source changed during bounded read"
                )
            return b"".join(chunks), before
        finally:
            os.close(fd)
    except OSError as exc:
        raise ReportRebuildError(
            "Cannot read Multisite bootstrap writer source safely"
        ) from exc


def validated_multisite_bootstrap_writer(
    repository: Path, historical: JsonObject, logical: str, source_buffer: SourceCapsule
) -> JsonObject | None:
    """Qualify only the optimizer capture's historical source and exact change."""
    current, before = _bounded_current(repository)
    if (
        len(current) == historical["bytes"]
        and hashlib.sha256(current).hexdigest() == historical["sha256"]
    ):
        return None
    binding = CAPTURES.get(source_buffer.prefix)
    aliases = (
        set()
        if binding is None
        else {
            "executions/" + lane + "/first-party-inputs/" + SOURCE
            for lane in binding[1]
        }
    )
    if (
        repository != repository.resolve()
        or source_buffer.repository != repository
        or binding is None
        or source_buffer.descriptor.capture.get("sha256") != binding[0]
        or historical != {"path": SOURCE, **HISTORICAL}
        or logical not in aliases
        or any(alias not in source_buffer.detached for alias in aliases)
        or any(
            source_buffer.descriptor.members.get(alias) != HISTORICAL
            for alias in aliases
        )
        or any(
            [
                path
                for group in source_buffer.descriptor.groups
                for original, path in group["resolved_paths"]
                if original == alias
            ]
            != [SOURCE]
            for alias in aliases
        )
    ):
        raise ReportRebuildError("Multisite bootstrap writer capture binding differs")
    source_buffer.fresh()
    captured = source_buffer.read_source(logical)
    if any(source_buffer.read_source(alias) != captured for alias in aliases):
        raise ReportRebuildError("Multisite bootstrap writer historical aliases differ")
    if not multisite_bootstrap_writer_matches(captured, current):
        raise ReportRebuildError(
            "Multisite bootstrap writer source differs beyond bootstrap source binding"
        )
    source_buffer.fresh()
    again, after = _bounded_current(repository)
    if (
        any(getattr(before, f) != getattr(after, f) for f in _FIELDS)
        or again != current
    ):
        raise ReportRebuildError(
            "Multisite bootstrap writer source changed during correspondence"
        )
    return {
        "path": SOURCE,
        "classification": "multisite_bootstrap_writer_binding",
        "original_member": logical,
        "original_bytes": HISTORICAL["bytes"],
        "original_sha256": HISTORICAL["sha256"],
        "whole_old_module_reconstructed": True,
        "all_other_old_source_bytes_exact": True,
        "current_regular_single_link_and_stable": True,
        "historical_native_execution_claimed": False,
        "bootstrap_publication_behavior_equivalent": False,
    }
