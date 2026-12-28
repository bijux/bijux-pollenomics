"""Authenticate the inventoried score-envelope code separately from old runs."""

from __future__ import annotations

import hashlib
from pathlib import Path

from ...contracts import JsonObject, ReportRebuildError
from ...ownership import _regular_confined_file
from ...retained_source import SourceCapsule

_ROOT = "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra_validation/"
_DESCRIPTOR_ROOT = "data/method-certification/"
_CONTEXTS = {
    _DESCRIPTOR_ROOT + "author-optimizer-diagnostic-source-capture": (
        "f865795aac7585e56c4cf44faac84496d339e1c176fc6ee111cba3cbc9b4ce93",
        "optimizer-diagnostics",
        "8ded3ec583cf54883c9dc59bda659837a2e61433",
    ),
    _DESCRIPTOR_ROOT + "author-site-evaluation-source-capture": (
        "76617093d6c0802273453bd9c4cdc68d2486e04baa146c4893ae7e441a090f7b",
        "holdout",
        "ba88d6d50d66a72bf8333f906577688218ccceef",
    ),
}
_SOURCE_EPOCH = "484fd110a3a0785c264a26a4d84bcccf12a8439e"
_ASSIMILATION_EPOCH = "72fa1e0eb9898db8bbbc61df3825ca774dbe9325"
_SOURCE_IDENTITIES = {
    _ROOT + "experiments/assimilation.py": (
        18380,
        "564a113458e9f737ca7da8a892a787d0bdda11bf41998c3f6893d9cc82c5a5b9",
        18434,
        "d21e731d9cf98f6ecae8db3ff4f0cefd1583e517dfbaa4ad55b70297652735df",
    ),
    _ROOT + "experiments/reading/evidence.py": (
        15660,
        "6210bce738700fcdda3f6f8175805656a47cc1f7e1bde2bc8392c94961578a5e",
        16225,
        "d065bd44fe61d0e2341f8a12051aaed918a4f85bf690b029b9062499297508af",
    ),
    _ROOT + "experiments/reading/scores.py": (
        19578,
        "3cfe4101b66db328b7452ff887e908cc5e0cb1c1e0cb0befca578cf17ba9ae6d",
        20088,
        "1f9c6b48b3750ece2d9477c2bd6860c5050ecef6f701a5f7d99fa58374839b8a",
    ),
    _ROOT + "experiments/score_values.py": (
        2084,
        "9395b128cf6b64285e86178d946563fe6b5da8423f2824aa1799a411f03e63d8",
        2751,
        "12060c48278ffa825431a8b573fe38a91f391ae6395a1c53f1443a6c27d11712",
    ),
    _ROOT + "experiments/scoring.py": (
        16857,
        "21234f4b4d2a3286b63bd2dcb512aa0b1c9398ab9fcc716264ccdad200338caf",
        16911,
        "23de69e6cc593bf8fa738a816e6ad936d9afaf89de99a12a73fc9ed60e689b30",
    ),
    _ROOT + "temporal/persistence/scoring.py": (
        9925,
        "3d254820f665c2ae0c2ff90dfe490628083799d2d9c3f18d560493d984a1e3e5",
        9979,
        "d14eb394f883ef52bced473c8a021511d0e8ad24805c9aa50d3738117006f226",
    ),
}
POLLEN_SCORE_ENVELOPE_SOURCES = frozenset(_SOURCE_IDENTITIES)


def _identity(data: bytes) -> JsonObject:
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def validated_pollen_score_envelope_source(
    repository: Path,
    historical: JsonObject,
    logical: str,
    source_buffer: SourceCapsule,
) -> JsonObject:
    """Accept only the inventoried historical sources and the reviewed successors."""
    name = historical.get("path")
    context = _CONTEXTS.get(source_buffer.prefix)
    pair = _SOURCE_IDENTITIES.get(name) if isinstance(name, str) else None
    if context is None or pair is None or not isinstance(name, str):
        raise ReportRebuildError("Unlisted pollen score envelope source")
    digest, lane, assimilation_revision = context
    old_size, old_sha, current_size, current_sha = pair
    epoch, revision = (
        (_ASSIMILATION_EPOCH, assimilation_revision)
        if name == _ROOT + "experiments/assimilation.py"
        else (_SOURCE_EPOCH, _SOURCE_EPOCH)
    )
    original_identity = {"bytes": old_size, "sha256": old_sha}
    current_identity = {"bytes": current_size, "sha256": current_sha}
    capsule = source_buffer.descriptor
    owners = [
        (group["historical_source_commit"], group["source_revision"], path)
        for group in capsule.groups
        for member, path in group["resolved_paths"]
        if member == logical
    ]
    if (
        repository.resolve() != repository
        or source_buffer.repository != repository
        or capsule.capture.get("sha256") != digest
        or logical != f"executions/{lane}/first-party-inputs/{name}"
        or logical not in source_buffer.detached
        or historical != {"path": name, **original_identity}
        or type(historical.get("bytes")) is not int
        or capsule.members.get(logical) != original_identity
        or owners != [(epoch, revision, name)]
        or _identity(source_buffer.read_source(logical)) != original_identity
    ):
        raise ReportRebuildError("Historical pollen score envelope binding differs")
    path = _regular_confined_file(repository, name, "current pollen score envelope")
    before = path.stat()
    if before.st_nlink != 1 or before.st_size != current_size:
        raise ReportRebuildError("Current pollen score envelope file identity differs")
    current = path.read_bytes()
    if _identity(current) != current_identity:
        raise ReportRebuildError("Current pollen score envelope bytes differ")
    source_buffer.fresh()
    again = _regular_confined_file(repository, name, "current pollen score envelope")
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
        raise ReportRebuildError("Pollen score envelope changed during verification")
    return {
        "path": name,
        "classification": "pollen_score_envelope_historical_transport",
        "original_member": logical,
        "historical_source_epoch": epoch,
        "retained_source_revision": revision,
        "original": original_identity,
        "current": current_identity,
        "current_execution_claimed": False,
    }
