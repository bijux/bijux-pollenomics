"""Keep the optimizer's archived OpenLand input distinct from the current intake."""

from __future__ import annotations

import hashlib
from pathlib import Path

from ...contracts import JsonObject, ReportRebuildError
from ...retained_source import SourceCapsule
from .landclim_correspondence import OPTIMIZER_CAPTURE

INTAKE_PRODUCER = "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/openland_intake.py"
_OPTIMIZER_CAPTURE_SHA256 = (
    "f865795aac7585e56c4cf44faac84496d339e1c176fc6ee111cba3cbc9b4ce93"
)
_OPTIMIZER_REVISION = "484fd110a3a0785c264a26a4d84bcccf12a8439e"
_OPTIMIZER_MEMBER = (
    "executions/optimizer-diagnostics/first-party-inputs/" + INTAKE_PRODUCER
)


def intake_byte_count_guard_matches(original: bytes, current: bytes) -> bool:
    """Recognize the sole reviewed change to the original tree-byte guard."""
    old_guard = b'        or not isinstance(entry.get("size"), int)\n'
    new_guard = b'        or type(entry.get("size")) is not int\n'
    return original.count(old_guard) == 1 and current == original.replace(
        old_guard, new_guard, 1
    )


def validated_optimizer_openland_intake(
    repository: Path,
    historical: JsonObject,
    logical: str,
    capsule: SourceCapsule,
    captured: bytes,
    current: bytes,
) -> JsonObject:
    """Allow the byte-count change only for the inventoried optimizer member."""
    original = {
        "bytes": 15256,
        "sha256": "850cd2d4401ad5d5cc5988e7ee85f37db816d6155a323c40bb2fc029c9e2d41e",
    }
    descriptor = capsule.descriptor
    owners = [
        (member, path, group["historical_source_commit"], group["source_revision"])
        for group in descriptor.groups
        for member, path in group["resolved_paths"]
        if member == logical or path == INTAKE_PRODUCER
    ]
    if (
        capsule.repository != repository.resolve()
        or capsule.prefix != OPTIMIZER_CAPTURE
        or descriptor.capture_name != "capture.json"
        or descriptor.capture.get("sha256") != _OPTIMIZER_CAPTURE_SHA256
        or type(historical.get("bytes")) is not int
        or historical != {"path": INTAKE_PRODUCER, **original}
        or logical != _OPTIMIZER_MEMBER
        or logical not in capsule.detached
        or descriptor.members.get(logical) != original
        or owners
        != [(logical, INTAKE_PRODUCER, _OPTIMIZER_REVISION, _OPTIMIZER_REVISION)]
        or len(captured) != original["bytes"]
        or hashlib.sha256(captured).hexdigest() != original["sha256"]
    ):
        raise ReportRebuildError("Optimizer OpenLand historical source binding differs")
    if not intake_byte_count_guard_matches(captured, current):
        raise ReportRebuildError(
            "Optimizer OpenLand source differs beyond the byte-count guard"
        )
    capsule.fresh()
    return {
        "path": INTAKE_PRODUCER,
        "classification": "openland_byte_count_guard_historical_transport",
        "original_member": logical,
        "historical_source_revision": _OPTIMIZER_REVISION,
        "historical": original,
        "current": {
            "bytes": len(current),
            "sha256": hashlib.sha256(current).hexdigest(),
        },
        "current_execution_claimed": False,
    }
