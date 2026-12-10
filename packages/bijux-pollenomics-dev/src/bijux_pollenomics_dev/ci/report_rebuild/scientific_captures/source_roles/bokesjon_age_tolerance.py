"""Bind the Bokesjon decimal age tolerance to its retained optimizer source."""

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
    "source_completion/bokesjon_native_counts.py"
)
_HISTORICAL_BYTES = 12388
HISTORICAL = {
    "bytes": _HISTORICAL_BYTES,
    "sha256": "ff164eebfacb69065023eaadfe7e7b0af86a99765e3808f44606084e27d23ded",
}
CAPTURE = "data/method-certification/author-optimizer-diagnostic-source-capture"
CAPTURE_SHA256 = "f865795aac7585e56c4cf44faac84496d339e1c176fc6ee111cba3cbc9b4ce93"
LOGICAL = "executions/optimizer-diagnostics/first-party-inputs/" + SOURCE

_REPLACEMENTS = (
    (
        b'    for name in ("cell-correspondence.csv", "report.json", "REPORT.md"):\n        ignored = subprocess.run(\n            [\n                "git",\n                "-C",\n                str(args.repository),\n                "check-ignore",\n                "--no-index",\n                "--quiet",\n                str(args.output / name),\n            ],\n            check=False,\n        )\n        if ignored.returncode:\n            raise ValueError("repository must ignore private output files")\n        tracked = subprocess.run(\n            [\n                "git",\n                "-C",\n                str(args.repository),\n                "ls-files",\n                "--error-unmatch",\n                "--",\n                str(args.output / name),\n            ],\n            stdout=subprocess.DEVNULL,\n            stderr=subprocess.DEVNULL,\n            check=False,\n        )\n        if tracked.returncode != 1:\n            raise ValueError("private output files must not be tracked")\n',
        b"",
    ),
    (b"import subprocess\n", b""),
    (
        b"from bijux_pollenomics_dev.ci.report_rebuild.artifact_paths import (\n    require_absent_artifact_output,\n)\n",
        b"",
    ),
    (
        b'def _repository_root(path: Path) -> Path:\n    """Identify the Git worktree root that owns local report artifacts."""\n    repository = path.resolve(strict=True)\n    result = subprocess.run(\n        ["git", "-C", str(repository), "rev-parse", "--show-toplevel"],\n        capture_output=True,\n        text=True,\n        check=False,\n    )\n    if result.returncode or Path(result.stdout.strip()).resolve() != repository:\n        raise ValueError("repository must be the Git worktree root")\n    return repository\n\n\n',
        b"",
    ),
    (b'    parser_.add_argument("--repository", type=Path, default=Path.cwd())\n', b""),
    (
        b"    args.output = require_absent_artifact_output(\n        _repository_root(args.repository), args.output\n    )\n",
        b"",
    ),
    (b"from decimal import Decimal\nfrom fractions import Fraction\n", b""),
    (b"from bijux_pollenomics.core.filesystem import BoundedInputTree\n", b""),
    (
        b'def _capture(path: Path, expected_sha256: str, error: str) -> bytes:\n    """Return the bounded bytes whose identity is checked before decoding."""\n    limit = 32 * 1024 * 1024\n    path = path.absolute()\n    with BoundedInputTree(\n        path.parent, max_bytes=limit, max_files=1, selected=path.name\n    ) as tree:\n        payload = tree.read(path, max_bytes=limit)\n    if hashlib.sha256(payload).hexdigest() != expected_sha256:\n        raise ValueError(error)\n    return payload\n',
        b"def _digest(path: Path) -> str:\n    return hashlib.sha256(path.read_bytes()).hexdigest()\n",
    ),
    (
        b"or not isinstance(value, (int, float, Decimal))",
        b"or not isinstance(value, (int, float))",
    ),
    (
        b'\n\ndef _age_fraction(value: object) -> Fraction:\n    """Bound decimal precision before constructing an exact age ratio."""\n    number = Decimal(str(value))\n    if not number.is_finite():\n        raise ValueError("Age label must be finite")\n    representation = number.as_tuple()\n    exponent = representation.exponent\n    if (\n        not isinstance(exponent, int)\n        or len(representation.digits) > 256\n        or abs(exponent) > 1024\n    ):\n        raise ValueError("Age decimal precision exceeds the supported bound")\n    return Fraction(number)\n',
        b"",
    ),
    (
        b'    payload = _capture(\n        path, WORKBOOK_SHA256, "B\xc3\xb6kesj\xc3\xb6n workbook bytes differ from retained receipt"\n    )\n    book = parser().open_workbook(file_contents=payload, formatting_info=True)\n',
        b'    if _digest(path) != WORKBOOK_SHA256:\n        raise ValueError("B\xc3\xb6kesj\xc3\xb6n workbook bytes differ from retained receipt")\n    book = parser().open_workbook(file_contents=path.read_bytes(), formatting_info=True)\n',
    ),
    (
        b'    payload = _capture(\n        path, RAW_SHA256, "Neotoma raw part bytes differ from retained receipt"\n    )\n    raw = json.loads(payload, parse_float=Decimal)\n',
        b'    if _digest(path) != RAW_SHA256:\n        raise ValueError("Neotoma raw part bytes differ from retained receipt")\n    raw = json.loads(path.read_text())\n',
    ),
    (
        b'\n    def restore_binary(value: Any) -> Any:\n        """Retain legacy decoded fields apart from the source age token."""\n        if isinstance(value, Decimal):\n            return float(value)\n        if isinstance(value, list):\n            return [restore_binary(item) for item in value]\n        if isinstance(value, dict):\n            return {key: restore_binary(item) for key, item in value.items()}\n        return value\n\n    result = []\n    for sample in samples:\n        restored = restore_binary(sample)\n        for original_age, restored_age in zip(\n            sample["ages"], restored["ages"], strict=True\n        ):\n            restored_age["age"] = original_age["age"]\n        result.append(restored)\n    return cast(list[dict[str, Any]], result)',
        b"    return cast(list[dict[str, Any]], samples)",
    ),
    (b"    ages_within_tolerance = 0\n", b""),
    (b'            or ages[0].get("chronologyid") != 38422\n', b""),
    (
        b'        ages_within_tolerance += abs(\n            _age_fraction(row["age_label"]) - _age_fraction(ages[0]["age"])\n        ) <= Fraction(1, 20)\n',
        b"",
    ),
    (
        b'        "age_labels_within_0_05_of_neotoma": ages_within_tolerance,\n',
        b'        "age_labels_within_0_05_of_neotoma": sum(\n            abs(difference) <= 0.05 for difference in age_differences\n        ),\n',
    ),
)


def bokesjon_age_tolerance_matches(captured: bytes, current: bytes) -> bool:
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
_MAX_BYTES = 16127


def _bounded_current(repository: Path) -> tuple[bytes, os.stat_result]:
    """Read at most the exact candidate length plus a sentinel from a stable file."""
    path = _regular_confined_file(
        repository, SOURCE, "current Bokesjon age comparison source"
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
                    "Bokesjon age comparison source is not a bounded attached regular file"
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
                    "Bokesjon age comparison source changed during bounded read"
                )
            return b"".join(chunks), before
        finally:
            os.close(fd)
    except OSError as exc:
        raise ReportRebuildError(
            "Cannot read Bokesjon age comparison source safely"
        ) from exc


def validated_bokesjon_age_tolerance(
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
        raise ReportRebuildError(
            "Bokesjon age comparison source capture binding differs"
        )
    source_buffer.fresh()
    captured = source_buffer.read_source(logical)
    if not bokesjon_age_tolerance_matches(captured, current):
        raise ReportRebuildError(
            "Bokesjon source differs beyond the reviewed age and capture changes"
        )
    source_buffer.fresh()
    again, after = _bounded_current(repository)
    if (
        any(getattr(before, f) != getattr(after, f) for f in _FIELDS)
        or again != current
    ):
        raise ReportRebuildError(
            "Bokesjon age comparison source changed during correspondence"
        )
    return {
        "path": SOURCE,
        "classification": "bokesjon_age_and_source_capture",
        "original_member": logical,
        "original_bytes": HISTORICAL["bytes"],
        "original_sha256": HISTORICAL["sha256"],
        "whole_old_module_reconstructed": True,
        "all_other_old_source_bytes_exact": True,
        "current_regular_single_link_and_stable": True,
        "historical_native_execution_claimed": False,
        "decimal_boundary_behavior_equivalent": False,
        "chronology_identity_behavior_equivalent": False,
        "source_substitution_behavior_equivalent": False,
        "private_output_admission_behavior_equivalent": False,
    }
