"""Retain original SVAR actors separately from the current numeric reader."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path

from bijux_pollenomics.core.filesystem import read_regular_file

from ...contracts import JsonObject, ReportRebuildError
from ...retained_source import SourceCapsule

SVAR_COLLECTION_SOURCE = "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/svar/collection.py"
_HISTORICAL = {
    "bytes": 15_781,
    "sha256": "78bcd83c7f2ec2d9002acf2aeedb470d2bebcae7c151c5a818ab1b73b13ed921",
}
_CURRENT = {
    "bytes": 16_502,
    "sha256": "09b5b01a07a72eae7e8b76a9c6f285a85b4218ac0b27c7b8406ffbd3ed304135",
}


def validated_svar_numeric_source(
    repository: Path,
    historical: JsonObject,
    logical: str,
    source_buffer: SourceCapsule,
) -> JsonObject:
    """Authenticate both actors without asserting equivalence or fresh execution."""
    if (
        repository != repository.resolve()
        or source_buffer.repository != repository
        or historical != {"path": SVAR_COLLECTION_SOURCE, **_HISTORICAL}
        or type(historical.get("bytes")) is not int
        or logical not in source_buffer.detached
        or source_buffer.descriptor.members.get(logical) != _HISTORICAL
        or [
            path
            for group in source_buffer.descriptor.groups
            for member, path in group["resolved_paths"]
            if member == logical
        ]
        != [SVAR_COLLECTION_SOURCE]
    ):
        raise ReportRebuildError("Historical SVAR numeric actor ownership differs")
    source_buffer.fresh()
    original = source_buffer.read_source(logical)
    if (
        len(original) != _HISTORICAL["bytes"]
        or sha256(original).hexdigest() != _HISTORICAL["sha256"]
    ):
        raise ReportRebuildError("Historical SVAR numeric actor bytes differ")
    current = read_regular_file(
        repository / SVAR_COLLECTION_SOURCE, max_bytes=64 * 1024
    )
    if (
        len(current) != _CURRENT["bytes"]
        or sha256(current).hexdigest() != _CURRENT["sha256"]
    ):
        raise ReportRebuildError(
            "Current SVAR numeric actor differs from its reviewed source"
        )
    source_buffer.fresh()
    if (
        read_regular_file(repository / SVAR_COLLECTION_SOURCE, max_bytes=64 * 1024)
        != current
    ):
        raise ReportRebuildError(
            "Current SVAR numeric actor changed during qualification"
        )
    return {
        "path": SVAR_COLLECTION_SOURCE,
        "classification": "historical_svar_numeric_actor",
        "historical": dict(_HISTORICAL),
        "current_counterpart": dict(_CURRENT),
        "current_execution_claimed": False,
        "numeric_equivalence_claimed": False,
    }
