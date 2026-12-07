"""Bind bounded development executable reads to one retained optimizer capture."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
import stat

from ...contracts import JsonObject, ReportRebuildError
from ...ownership import _regular_confined_file
from ...retained_source import SourceCapsule

CAPTURE = "data/method-certification/author-optimizer-diagnostic-source-capture"
CAPTURE_SHA256 = "f865795aac7585e56c4cf44faac84496d339e1c176fc6ee111cba3cbc9b4ce93"
_LOGICAL_PREFIX = "executions/optimizer-diagnostics/first-party-inputs/"
# Each pair reverses one reviewed bounded-read edit; all other old bytes survive.
_SPECS: dict[str, tuple[int, str, int, tuple[tuple[bytes, bytes], ...]]] = {
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/development_design.py": (
        16146,
        "d07060d47f1c065c927a548aca87faf16ecf4690813900260afb93060b22eb0d",
        17498,
        (
            (
                b"\nfrom __future__ import annotations\n\nfrom dataclasses import dataclass\nimport hashlib\nimport json\n",
                b"\nfrom __future__ import annotations\n\nfrom collections.abc import Iterator\nfrom dataclasses import dataclass\nimport hashlib\nimport json\n",
            ),
            (
                b'    return FrozenDevelopmentDesign(canonical_design_json, digest, payload)\n\n\ndef validate_attempt_against_design(\n    design: FrozenDevelopmentDesign,\n    attempt: dict[str, object],\n    *,\n    verify_executable_bytes: bool = True,\n    executable_descriptor: int | None = None,\n) -> tuple[str, ...]:\n    """Refuse any trial choice not enumerated by the frozen design."""\n    authoritative = validate_development_design(\n',
                b'    return FrozenDevelopmentDesign(canonical_design_json, digest, payload)\n\n\ndef bounded_executable_blocks(descriptor: int, expected_size: int) -> Iterator[bytes]:\n    """Read the captured size plus an overflow sentinel, restoring the offset."""\n    if type(expected_size) is not int or expected_size < 0:\n        raise DevelopmentDesignError("declared_executable_digest_mismatch")\n    os.lseek(descriptor, 0, os.SEEK_SET)\n    try:\n        if os.fstat(descriptor).st_size != expected_size:\n            raise DevelopmentDesignError("declared_executable_digest_mismatch")\n        remaining = expected_size\n        while remaining:\n            block = os.read(descriptor, min(1024 * 1024, remaining))\n            if not block:\n                raise DevelopmentDesignError("declared_executable_digest_mismatch")\n            remaining -= len(block)\n            yield block\n        if os.read(descriptor, 1):\n            raise DevelopmentDesignError("declared_executable_digest_mismatch")\n        if os.fstat(descriptor).st_size != expected_size:\n            raise DevelopmentDesignError("declared_executable_digest_mismatch")\n    finally:\n        os.lseek(descriptor, 0, os.SEEK_SET)\n\n\ndef validate_attempt_against_design(\n    design: FrozenDevelopmentDesign,\n    attempt: dict[str, object],\n    *,\n    verify_executable_bytes: bool = True,\n    executable_descriptor: int | None = None,\n    executable_size: int | None = None,\n) -> tuple[str, ...]:\n    """Refuse any trial choice not enumerated by the frozen design."""\n    authoritative = validate_development_design(\n',
            ),
            (
                b'            try:\n                if executable_descriptor is None:\n                    with executable.open("rb") as stream:\n                        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):\n                            raise DevelopmentDesignError(\n                                "declared_executable_not_regular_file"\n                            )\n                        for block in iter(lambda: stream.read(1024 * 1024), b""):\n                            digest.update(block)\n                else:\n                    descriptor_stat = os.fstat(executable_descriptor)\n',
                b'            try:\n                if executable_descriptor is None:\n                    with executable.open("rb") as stream:\n                        info = os.fstat(stream.fileno())\n                        if not stat.S_ISREG(info.st_mode):\n                            raise DevelopmentDesignError(\n                                "declared_executable_not_regular_file"\n                            )\n                        for block in bounded_executable_blocks(\n                            stream.fileno(), info.st_size\n                        ):\n                            digest.update(block)\n                else:\n                    descriptor_stat = os.fstat(executable_descriptor)\n',
            ),
            (
                b'                        raise DevelopmentDesignError(\n                            "declared_executable_not_regular_file"\n                        )\n                    os.lseek(executable_descriptor, 0, os.SEEK_SET)\n                    while block := os.read(executable_descriptor, 1024 * 1024):\n                        digest.update(block)\n                    os.lseek(executable_descriptor, 0, os.SEEK_SET)\n            except OSError as exc:\n                raise DevelopmentDesignError("declared_executable_unreadable") from exc\n            if digest.hexdigest() != declared["executable_sha256"]:\n',
                b'                        raise DevelopmentDesignError(\n                            "declared_executable_not_regular_file"\n                        )\n                    size = (\n                        descriptor_stat.st_size\n                        if executable_size is None\n                        else executable_size\n                    )\n                    for block in bounded_executable_blocks(executable_descriptor, size):\n                        digest.update(block)\n            except OSError as exc:\n                raise DevelopmentDesignError("declared_executable_unreadable") from exc\n            if digest.hexdigest() != declared["executable_sha256"]:\n',
            ),
        ),
    ),
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/experiment_ledger.py": (
        23589,
        "a2182ebd8ce332a02a9de2590df1d386789c217fde7108dc6683a783c3c3e7ab",
        23699,
        (
            (
                b'    spec: dict[str, object],\n    *,\n    executable_descriptor: int | None = None,\n) -> str:\n    """Reserve a unique development trial and persist its full planned inputs."""\n    if set(spec) != _START_FIELDS:\n',
                b'    spec: dict[str, object],\n    *,\n    executable_descriptor: int | None = None,\n    executable_size: int | None = None,\n) -> str:\n    """Reserve a unique development trial and persist its full planned inputs."""\n    if set(spec) != _START_FIELDS:\n',
            ),
            (
                b'        raise ExperimentLedgerError("invocation_thread_budget_not_enforced")\n    try:\n        validate_attempt_against_design(\n            design, spec, executable_descriptor=executable_descriptor\n        )\n    except DevelopmentDesignError as exc:\n        raise ExperimentLedgerError(exc.reason_code) from exc\n',
                b'        raise ExperimentLedgerError("invocation_thread_budget_not_enforced")\n    try:\n        validate_attempt_against_design(\n            design,\n            spec,\n            executable_descriptor=executable_descriptor,\n            executable_size=executable_size,\n        )\n    except DevelopmentDesignError as exc:\n        raise ExperimentLedgerError(exc.reason_code) from exc\n',
            ),
        ),
    ),
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/trial_runner.py": (
        10864,
        "9b79130a3aa511698efc686edc66d52ab615d5d955f1128eba7604ebeb8f9bad",
        11314,
        (
            (
                b"import time\nfrom typing import Any, cast\n\nfrom .experiment_ledger import (\n    ExperimentLedgerError,\n    finish_development_attempt,\n",
                b"import time\nfrom typing import Any, cast\n\nfrom .development_design import DevelopmentDesignError, bounded_executable_blocks\nfrom .experiment_ledger import (\n    ExperimentLedgerError,\n    finish_development_attempt,\n",
            ),
            (
                b'\n\ndef _freeze_executable(\n    ledger_root: Path, run_id: str, descriptor: int, expected_sha256: str\n) -> Path:\n    frozen = ledger_root / run_id / ".development-executable"\n    destination = os.open(frozen, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o500)\n    digest = hashlib.sha256()\n    try:\n        os.lseek(descriptor, 0, os.SEEK_SET)\n        while block := os.read(descriptor, 1024 * 1024):\n            digest.update(block)\n            offset = 0\n            while offset < len(block):\n                offset += os.write(destination, block[offset:])\n        os.fsync(destination)\n    except BaseException:\n        frozen.unlink(missing_ok=True)\n        raise\n',
                b'\n\ndef _freeze_executable(\n    ledger_root: Path,\n    run_id: str,\n    descriptor: int,\n    expected_sha256: str,\n    expected_size: int,\n) -> Path:\n    frozen = ledger_root / run_id / ".development-executable"\n    destination = os.open(frozen, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o500)\n    digest = hashlib.sha256()\n    try:\n        for block in bounded_executable_blocks(descriptor, expected_size):\n            digest.update(block)\n            offset = 0\n            while offset < len(block):\n                offset += os.write(destination, block[offset:])\n        os.fsync(destination)\n    except DevelopmentDesignError as exc:\n        frozen.unlink(missing_ok=True)\n        raise ExperimentLedgerError(\n            "executable_identity_changed_before_launch"\n        ) from exc\n    except BaseException:\n        frozen.unlink(missing_ok=True)\n        raise\n',
            ),
            (
                b'    except OSError as exc:\n        raise ExperimentLedgerError("declared_executable_unreadable") from exc\n    try:\n        run_id = start_development_attempt(\n            Path(ledger_root), spec, executable_descriptor=executable_descriptor\n        )\n    except BaseException:\n        os.close(executable_descriptor)\n',
                b'    except OSError as exc:\n        raise ExperimentLedgerError("declared_executable_unreadable") from exc\n    try:\n        executable_size = os.fstat(executable_descriptor).st_size\n        run_id = start_development_attempt(\n            Path(ledger_root),\n            spec,\n            executable_descriptor=executable_descriptor,\n            executable_size=executable_size,\n        )\n    except BaseException:\n        os.close(executable_descriptor)\n',
            ),
            (
                b"            run_id,\n            executable_descriptor,\n            _declared_executable_sha256(spec),\n        )\n        if _interruption_signal() is None:\n            process = subprocess.Popen(\n",
                b"            run_id,\n            executable_descriptor,\n            _declared_executable_sha256(spec),\n            executable_size,\n        )\n        if _interruption_signal() is None:\n            process = subprocess.Popen(\n",
            ),
        ),
    ),
}

SOURCES = frozenset(_SPECS)
_FIELDS = (
    "st_dev",
    "st_ino",
    "st_mode",
    "st_nlink",
    "st_size",
    "st_mtime_ns",
    "st_ctime_ns",
)


def is_historical_executable_reader(historical: JsonObject) -> bool:
    """Select only the three historical identities covered by this role."""
    name = historical.get("path")
    if not isinstance(name, str) or name not in _SPECS:
        return False
    size, digest, _, _ = _SPECS[name]
    return historical == {"path": name, "bytes": size, "sha256": digest}


def executable_reader_matches(name: str, captured: bytes, current: bytes) -> bool:
    """Reconstruct the complete old module from its exact reviewed replacements."""
    if name not in _SPECS:
        return False
    size, digest, current_size, changes = _SPECS[name]
    if (
        len(captured) != size
        or hashlib.sha256(captured).hexdigest() != digest
        or len(current) != current_size
    ):
        return False
    for old, new in changes:
        if current.count(new) != 1:
            return False
        current = current.replace(new, old, 1)
    return current == captured


def _bounded_current(repository: Path, name: str) -> tuple[bytes, os.stat_result]:
    """Read one held role at most its larger exact revision size plus a sentinel."""
    path = _regular_confined_file(repository, name, "current executable reader")
    maximum = max(_SPECS[name][0], _SPECS[name][2])
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(path, flags)
        try:
            before = os.fstat(fd)
            attached = path.lstat()
            if (
                not stat.S_ISREG(before.st_mode)
                or before.st_nlink != 1
                or any(
                    getattr(before, field) != getattr(attached, field)
                    for field in _FIELDS
                )
                or before.st_size > maximum
            ):
                raise ReportRebuildError(
                    "Executable reader is not a bounded attached regular file"
                )
            chunks: list[bytes] = []
            remaining = maximum + 1
            while remaining:
                block = os.read(fd, remaining)
                if not block:
                    break
                chunks.append(block)
                remaining -= len(block)
            after, attached_after = os.fstat(fd), path.lstat()
            if not remaining or any(
                getattr(before, field) != getattr(other, field)
                for other in (after, attached_after)
                for field in _FIELDS
            ):
                raise ReportRebuildError(
                    "Executable reader changed during bounded read"
                )
            return b"".join(chunks), before
        finally:
            os.close(fd)
    except OSError as exc:
        raise ReportRebuildError("Cannot read executable reader safely") from exc


def validated_development_executable_reader(
    repository: Path, historical: JsonObject, logical: str, source_buffer: SourceCapsule
) -> JsonObject | None:
    """Admit only this capture's exact old bytes and reviewed bounded-read edit."""
    name = historical.get("path")
    if not isinstance(name, str) or name not in SOURCES:
        raise ReportRebuildError("Executable reader source differs")
    current, before = _bounded_current(repository, name)
    size, digest, _, _ = _SPECS[name]
    if (
        len(current) == historical["bytes"]
        and hashlib.sha256(current).hexdigest() == historical["sha256"]
    ):
        return None
    member = {"bytes": size, "sha256": digest}
    if (
        repository != repository.resolve()
        or source_buffer.repository != repository
        or source_buffer.prefix != CAPTURE
        or source_buffer.descriptor.capture.get("sha256") != CAPTURE_SHA256
        or historical != {"path": name, **member}
        or logical != _LOGICAL_PREFIX + name
        or logical not in source_buffer.detached
        or source_buffer.descriptor.members.get(logical) != member
        or [
            path
            for group in source_buffer.descriptor.groups
            for original, path in group["resolved_paths"]
            if original == logical
        ]
        != [name]
    ):
        raise ReportRebuildError("Executable reader capture binding differs")
    source_buffer.fresh()
    captured = source_buffer.read_source(logical)
    if not executable_reader_matches(name, captured, current):
        raise ReportRebuildError(
            "Executable reader differs beyond its bounded-read edit"
        )
    source_buffer.fresh()
    again, after = _bounded_current(repository, name)
    if (
        any(getattr(before, f) != getattr(after, f) for f in _FIELDS)
        or again != current
    ):
        raise ReportRebuildError("Executable reader changed during correspondence")
    return {
        "path": name,
        "classification": "bounded_development_executable_reader",
        "original_member": logical,
        "original_bytes": size,
        "original_sha256": digest,
        "whole_old_module_reconstructed": True,
        "all_other_old_source_bytes_exact": True,
        "current_regular_single_link_and_stable": True,
        "historical_native_execution_claimed": False,
    }
