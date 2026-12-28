"""Keep imported historical SVAR selection separate from the current spatial rule."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path

from bijux_pollenomics.core.filesystem import read_regular_file

from ...contracts import JsonObject, ReportRebuildError
from ...ownership import _regular_confined_file
from ...retained_source import SourceCapsule

_FIELDWORK = "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/fieldwork"
SVAR_CANDIDATE_SOURCE = f"{_FIELDWORK}/candidate_registry.py"
SVAR_SURFACE_SOURCE = f"{_FIELDWORK}/svar_surface_distance.py"
_HISTORICAL = {
    "bytes": 10426,
    "sha256": "04796fa705c5a9d21063e43b0d4339ac0c90b7ff07e7dbb26642001d0d0719e4",
}
_CURRENT = {
    SVAR_CANDIDATE_SOURCE: {
        "bytes": 19806,
        "sha256": "5b83035c4638403347571d004d64692fc39c87d9eefa403a1adba2ee3ee17ad7",
    },
    SVAR_SURFACE_SOURCE: {
        "bytes": 6176,
        "sha256": "23208a9c290c860bed073c2da73409760898fc16c1711caf416c101a222c32cf",
    },
}


def _read_actor(repository: Path, name: str) -> bytes:
    source = _regular_confined_file(repository, name, "current SVAR surface actor")
    if source.stat().st_nlink != 1:
        raise ReportRebuildError("Current SVAR surface actor must be single-link")
    return read_regular_file(source, max_bytes=64 * 1024)


def validated_svar_surface_source(
    repository: Path, historical: JsonObject, logical: str, source_buffer: SourceCapsule
) -> JsonObject:
    """Check the fixed imported bytes and both current surface actor files."""
    if (
        repository != repository.resolve()
        or source_buffer.repository != repository
        or historical != {"path": SVAR_CANDIDATE_SOURCE, **_HISTORICAL}
        or type(historical.get("bytes")) is not int
        or logical not in source_buffer.detached
        or source_buffer.descriptor.members.get(logical) != _HISTORICAL
        or [
            path
            for group in source_buffer.descriptor.groups
            for member, path in group["resolved_paths"]
            if member == logical
        ]
        != [SVAR_CANDIDATE_SOURCE]
    ):
        raise ReportRebuildError("Historical SVAR candidate actor ownership differs")
    source_buffer.fresh()
    original = source_buffer.read_source(logical)
    if {"bytes": len(original), "sha256": sha256(original).hexdigest()} != _HISTORICAL:
        raise ReportRebuildError("Historical SVAR candidate actor bytes differ")
    current = {}
    for path, identity in _CURRENT.items():
        body = _read_actor(repository, path)
        if {"bytes": len(body), "sha256": sha256(body).hexdigest()} != identity:
            raise ReportRebuildError("Current SVAR surface actor differs: " + path)
        current[path] = body
    source_buffer.fresh()
    for path, body in current.items():
        if _read_actor(repository, path) != body:
            raise ReportRebuildError("Current SVAR surface actor changed: " + path)
    return {
        "path": SVAR_CANDIDATE_SOURCE,
        "classification": "historical_svar_candidate_actor",
        "historical": dict(_HISTORICAL),
        "current_counterparts": {
            path: dict(identity) for path, identity in _CURRENT.items()
        },
        "current_execution_claimed": False,
        "selection_equivalence_claimed": False,
    }
