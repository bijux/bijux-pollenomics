"""Keep the archived optimizer inputs distinct from the current replay reader."""

from __future__ import annotations

import hashlib
from pathlib import Path

from bijux_pollenomics.core.filesystem import BoundedInputTree

from ...contracts import JsonObject, ReportRebuildError
from ...ownership import _regular_confined_file
from ...retained_source import SourceCapsule

_DEV = "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/"
OPTIMIZER_CAPTURE = (
    "data/method-certification/author-optimizer-diagnostic-source-capture"
)
_CAPTURE_SHA256 = "f865795aac7585e56c4cf44faac84496d339e1c176fc6ee111cba3cbc9b4ce93"
_REVISION = "484fd110a3a0785c264a26a4d84bcccf12a8439e"
_MEMBER_PREFIX = "executions/optimizer-diagnostics/first-party-inputs/"
_SUPPORT = (
    _DEV + "source_completion/essd/replay_support.py",
    5934,
    "5e2ae6f8b90dc3bb7e8754d39942756db3031632f27b030bd95c21d022065db8",
)

# Only these two comparison readers have reviewed current counterparts.
_SOURCE_PAIRS = {
    _DEV + "essd_reproduction/author_example_correspondence.py": (
        15613,
        "d9ad52964f545a5ba5ca14f4e3a5f06f50e3e9a9904fa1f0d029f3d924874ffa",
        17367,
        "4822101c04aff28370536184e16d54c241d3af2076f401e4c7dfd89b55d50991",
    ),
    _DEV + "source_completion/essd/author_example_correspondence.py": (
        5626,
        "71c0f5194559bd2da6bc5fb1a12dd77b4482d34bc3b0f9d4b40adc39190a0099",
        6674,
        "d4bf56a223fee4df09c0a75ef6b21e41a6369551298635e74f06a276a6fda7c0",
    ),
}
LANDCLIM_CORRESPONDENCE_SOURCES = frozenset(_SOURCE_PAIRS)


def validated_landclim_correspondence(
    repository: Path, historical: JsonObject, logical: str, capsule: SourceCapsule
) -> JsonObject:
    """Bind the specific optimizer member to its exact historical and current bytes."""
    name = historical.get("path")
    pair = _SOURCE_PAIRS.get(name) if isinstance(name, str) else None
    if not isinstance(name, str) or pair is None:
        raise ReportRebuildError("Unknown LandClim correspondence source role")
    old_size, old_sha, current_size, current_sha = pair
    original = {"bytes": old_size, "sha256": old_sha}
    descriptor = capsule.descriptor
    owners = [
        (member, path, group["historical_source_commit"], group["source_revision"])
        for group in descriptor.groups
        for member, path in group["resolved_paths"]
        if member == logical or path == name
    ]
    if (
        capsule.repository != repository.resolve()
        or capsule.prefix != OPTIMIZER_CAPTURE
        or descriptor.capture_name != "capture.json"
        or descriptor.capture.get("sha256") != _CAPTURE_SHA256
        or type(historical.get("bytes")) is not int
        or historical != {"path": name, **original}
        or logical != _MEMBER_PREFIX + name
        or logical not in capsule.detached
        or descriptor.members.get(logical) != original
        or owners != [(logical, name, _REVISION, _REVISION)]
    ):
        raise ReportRebuildError("LandClim correspondence historical binding differs")
    body = capsule.read_source(logical)
    if len(body) != old_size or hashlib.sha256(body).hexdigest() != old_sha:
        raise ReportRebuildError("LandClim correspondence historical bytes differ")
    for relative, size, digest in ((name, current_size, current_sha), _SUPPORT):
        source = _regular_confined_file(
            repository, relative, "LandClim correspondence source"
        )
        try:
            with BoundedInputTree(
                source.parent, max_bytes=size, max_files=1, selected=source.name
            ) as tree:
                body = tree.read(source)
                if len(body) != size or hashlib.sha256(body).hexdigest() != digest:
                    raise ReportRebuildError(
                        "LandClim current correspondence bytes differ"
                    )
                tree.validate()
        except ValueError as error:
            raise ReportRebuildError(
                "LandClim correspondence source must remain a stable ordinary file"
            ) from error
    capsule.fresh()
    return {
        "classification": "landclim_replay_correspondence_historical_transport",
        "path": name,
        "original_member": logical,
        "historical_source_revision": _REVISION,
        "historical": original,
        "current": {"bytes": current_size, "sha256": current_sha},
        "current_execution_claimed": False,
        "historical_callable_execution_claimed": False,
    }
