"""Keep the fixed atlas chronology packet distinct from current release diagnostics."""

from __future__ import annotations

import hashlib
from pathlib import Path

from ...contracts import JsonObject, ReportRebuildError
from ...ownership import _regular_confined_file
from ...retained_source import SourceCapsule

_ROOT = "packages/bijux-pollenomics/src/bijux_pollenomics/"
_CAPTURE_PREFIX = "data/atlas/sample-chronology-source-view-capture"
_CAPTURE_SHA256 = "2491a59a0d5cde5dffd05397c4a7dcc95ab98ba922019863e5ea2662681dba62"
_HISTORICAL_EPOCH = "63fe7e57c597d6a0a0b8b80befa8331950b231cd"
_RETAINED_REVISION = "1286cd6b74e3cbe87a2cc94851a11cc8f941375c"
_SOURCE_PAIRS: dict[str, tuple[int, str, int, str]] = {
    _ROOT + "governance/release_readiness.py": (
        13183,
        "6c6ef0b12fab5ed68325cd5079346048c4051e24238959e339a92f3b69ad72ca",
        13343,
        "a068ff3d36f647eda327d6846dc144b2a156fb1a78de00bbdf5f9dfce7c5824e",
    ),
    _ROOT + "governance/repository_truth/portfolio.py": (
        18399,
        "0e649a36d4c59e1af5dfd9a167fb0bd63bc65fa93f0b1f626fc1f5c789ce9046",
        18474,
        "dbb867706af760b0ceb792b011a17053473f470ec12a4e7e0be82332bd2f565e",
    ),
    _ROOT + "governance/repository_truth/release/credibility.py": (
        7320,
        "f2977f4e77fe7fd9e8fbce2cf648c24e53db6cd8d53ea5ea85e0f1b734c62252",
        7054,
        "560b4e2441d91e3cdfb7767d109d1a7f857b4b8024364ef7224ea1e700012c1e",
    ),
    _ROOT + "governance/repository_truth/release/extensibility.py": (
        3587,
        "46745681dcabfe4bf3fb25b7333a7a62455f360bcd9b5cc64b38d93b80c350f3",
        3815,
        "39feff7a28f57059b47f6036e207a4c14889067fa1f550262d3cfdbc831b0674",
    ),
    _ROOT + "governance/repository_truth/release/honesty.py": (
        4960,
        "8c8c8a6a9b334cf6b2a8e47ba64c36d4b52fa3f1ef0e3cc02bd7b19da35167e6",
        3436,
        "a5fb0e0994b684689c91945f287219f9ceaa1c582169626c95880b1912ca1f00",
    ),
    _ROOT + "governance/repository_truth/release/refusal.py": (
        6154,
        "37ba840a0d4b6b37f0f776ca386e6ea82a74fe5a3039351e88aec4ea26f8e17e",
        5060,
        "b892834fe26a32ba248207c19411e7db813667b7df8caaba7c7f0f4ac4781c81",
    ),
}
RELEASE_DIAGNOSTIC_SOURCES = frozenset(_SOURCE_PAIRS)


def validated_atlas_release_diagnostic_source(
    repository: Path, name: str, logical: str, source_buffer: SourceCapsule
) -> JsonObject:
    """Authenticate the two byte identities without extending historical execution."""
    pair = _SOURCE_PAIRS.get(name)
    if pair is None:
        raise ReportRebuildError("Unlisted atlas release diagnostic source")
    original_count, original_sha, current_count, current_sha = pair
    original_identity = {"bytes": original_count, "sha256": original_sha}
    capsule = source_buffer.descriptor
    owners = [
        (group["historical_source_commit"], group["source_revision"], path)
        for group in capsule.groups
        for member, path in group["resolved_paths"]
        if member == logical
    ]
    if (
        repository != repository.resolve()
        or source_buffer.repository != repository
        or source_buffer.prefix != _CAPTURE_PREFIX
        or capsule.capture.get("sha256") != _CAPTURE_SHA256
        or logical != "source/" + name
        or logical not in source_buffer.detached
        or capsule.members.get(logical) != original_identity
        or owners != [(_HISTORICAL_EPOCH, _RETAINED_REVISION, name)]
    ):
        raise ReportRebuildError("Atlas release diagnostic original binding differs")

    original = source_buffer.read_source(logical)
    if (
        len(original) != original_count
        or hashlib.sha256(original).hexdigest() != original_sha
    ):
        raise ReportRebuildError("Atlas release diagnostic retained bytes differ")
    path = _regular_confined_file(repository, name, "current atlas release diagnostic")
    before = path.stat()
    if before.st_nlink != 1 or before.st_size != current_count:
        raise ReportRebuildError(
            "Current atlas release diagnostic is linked or has a different size"
        )
    current = path.read_bytes()
    if (
        len(current) != current_count
        or hashlib.sha256(current).hexdigest() != current_sha
    ):
        raise ReportRebuildError("Current atlas release diagnostic bytes differ")
    source_buffer.fresh()
    again = _regular_confined_file(repository, name, "current atlas release diagnostic")
    after = again.stat()
    fields = (
        "st_dev",
        "st_ino",
        "st_mode",
        "st_nlink",
        "st_size",
        "st_mtime_ns",
        "st_ctime_ns",
    )
    if (
        any(getattr(before, field) != getattr(after, field) for field in fields)
        or again.read_bytes() != current
    ):
        raise ReportRebuildError(
            "Current atlas release diagnostic changed during verification"
        )
    return {
        "path": name,
        "classification": "atlas_release_diagnostic_historical_transport",
        "original_member": logical,
        "historical_source_epoch": _HISTORICAL_EPOCH,
        "retained_source_revision": _RETAINED_REVISION,
        "original": original_identity,
        "current": {"bytes": current_count, "sha256": current_sha},
        "current_execution_claimed": False,
        "historical_callable_execution_claimed": False,
        "numerical_equivalence_claimed": False,
    }
