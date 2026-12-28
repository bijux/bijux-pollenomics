"""Retain captured Neotoma country sources alongside the reviewed live files."""

from __future__ import annotations

import hashlib
from pathlib import Path

from bijux_pollenomics.core.filesystem import BoundedInputTree

from ...contracts import JsonObject, ReportRebuildError
from ...ownership import _regular_confined_file
from ...retained_source import SourceCapsule

_SOURCE_PREFIX = (
    "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/neotoma/"
)
_ATLAS_CAPTURE = "data/atlas/sample-chronology-source-view-capture"
_OPTIMIZER_CAPTURE = (
    "data/method-certification/author-optimizer-diagnostic-source-capture"
)
_CONTEXTS = {
    _ATLAS_CAPTURE: (
        "2491a59a0d5cde5dffd05397c4a7dcc95ab98ba922019863e5ea2662681dba62",
        "source/",
        "63fe7e57c597d6a0a0b8b80befa8331950b231cd",
        "1286cd6b74e3cbe87a2cc94851a11cc8f941375c",
    ),
    _OPTIMIZER_CAPTURE: (
        "f865795aac7585e56c4cf44faac84496d339e1c176fc6ee111cba3cbc9b4ce93",
        "executions/optimizer-diagnostics/first-party-inputs/",
        "f5ab77edcd3affee65723074d21b83161b4bf542",
        "f5ab77edcd3affee65723074d21b83161b4bf542",
    ),
}
# Each pair records byte size and SHA-256, first captured and then reviewed live.
_SOURCE_PAIRS: dict[str, tuple[int, str, int, str]] = {
    _SOURCE_PREFIX + "context_points/projection.py": (
        10663,
        "12de88ba6b4fbd9911e7ff9813f27a02c0cd082e3e2f2061f05fc98a966ed8ed",
        11255,
        "f64cf13d12bfa867a718555d30d9a5687c768bbd89e6e2282cf50ac76f46b10e",
    ),
    _SOURCE_PREFIX + "country/decisions.py": (
        5011,
        "a65058d9496e062154bf39f3aa05f71701e39cc33bd354926cd5e79945fe7b6f",
        5767,
        "4bc48ce559ada4dac476110daed54e9a8767955d54adce9980663bf556a9c58f",
    ),
    _SOURCE_PREFIX + "production/constants.py": (
        481,
        "c891eacf4f1be2df049aac2668621c731ea089b02dc5570ec9f12bece91e82bd",
        481,
        "ccdf2416e4e954adcf6fa20a4e61a7c886edf93b4349259583541953501719fe",
    ),
    _SOURCE_PREFIX + "production/identity.py": (
        924,
        "2fdf132a1a9ac2c106829c9fd99058bba0087403fe6624ccec48a4d872c98054",
        1084,
        "dbfce424ffd1c5f15a1a7e0c8abe2c26b5daa5025c1faf2111dff2191076ae9c",
    ),
    _SOURCE_PREFIX + "relational/builder.py": (
        1527,
        "a0b3326874e2bcdd4dd63a00226881ede5581b1734d882ad5b82466fdb5a2d5d",
        1862,
        "434115c167678c7fc2cb53776ef3e88d135de216995159fefefe794905eeabb8",
    ),
    _SOURCE_PREFIX + "relational/contracts.py": (
        1049,
        "0253a7a5f19f0f5da42d586a132bdacd993b92da4dd6b4ab58b6858a84ba1a04",
        1016,
        "0322ee90915afaa8330141087cfb482ca5b1abe0ccbb438df527a0b7b147f4ec",
    ),
    _SOURCE_PREFIX + "relational/country.py": (
        7057,
        "07b6e0e55da3db5f5dc35fb0cceac88c703684ec1486eb04bb63bc09a420951e",
        8305,
        "5d6b2706c16c390fec0108f6eeec81c9b6569546f49200c98cede460af83f8c0",
    ),
    _SOURCE_PREFIX + "relational/projection/site_hierarchy.py": (
        5912,
        "3740b3b61eef48f184ed21a3cb4f6ae43cc3a9ef6c7818614e0d969887330c59",
        8070,
        "b46f9ad239385c7b3e6a90684d863234276aba3f577777d1e06d1741ce7af96f",
    ),
    _SOURCE_PREFIX + "relational/reconciliation.py": (
        5025,
        "9ff4847b0e7999519f56409e3c8a13bc25b64dc0be29b344ad816985bbebfbfb",
        10056,
        "a2a6d7bbefed5730b55c9559015f853308bc0aa0cbb3c40aca7a79a8072ae1f3",
    ),
}
NEOTOMA_COUNTRY_CLAIM_SOURCES = frozenset(_SOURCE_PAIRS)
NEOTOMA_COUNTRY_CLAIM_CAPTURES = frozenset(_CONTEXTS)
_ATLAS_FOOTPRINT_ONLY = {
    _SOURCE_PREFIX + "production/constants.py",
    _SOURCE_PREFIX + "production/identity.py",
}
_CURRENT_CLAIM_OWNER = _SOURCE_PREFIX + "country/claims.py"
_CURRENT_CLAIM_OWNER_BYTES = 3423
_CURRENT_CLAIM_OWNER_SHA256 = (
    "61a90461db0c109b325d2cc233439555399f2b24e0ef4e0e81d087f6612f9c26"
)


def validated_neotoma_country_claim_source(
    repository: Path, historical: JsonObject, logical: str, source_buffer: SourceCapsule
) -> JsonObject:
    """Authenticate one historical member and its reviewed live counterpart."""
    name = historical.get("path")
    pair = _SOURCE_PAIRS.get(name) if isinstance(name, str) else None
    context = _CONTEXTS.get(source_buffer.prefix)
    if not isinstance(name, str) or pair is None or context is None:
        raise ReportRebuildError("Unlisted Neotoma country claim source context")
    old_bytes, old_sha, current_bytes, current_sha = pair
    capture_sha, member_prefix, original_epoch, effective_revision = context
    original_identity = {"bytes": old_bytes, "sha256": old_sha}
    descriptor = source_buffer.descriptor
    owners = [
        (member, path, group["historical_source_commit"], group["source_revision"])
        for group in descriptor.groups
        for member, path in group["resolved_paths"]
        if member == logical or path == name
    ]
    if (
        repository != repository.resolve()
        or source_buffer.repository != repository
        or descriptor.capture_name != "capture.json"
        or descriptor.capture.get("sha256") != capture_sha
        or type(historical.get("bytes")) is not int
        or historical != {"path": name, **original_identity}
        or logical != member_prefix + name
        or logical not in source_buffer.detached
        or descriptor.members.get(logical) != original_identity
        or owners != [(logical, name, original_epoch, effective_revision)]
    ):
        raise ReportRebuildError("Neotoma country claim historical binding differs")

    original = source_buffer.read_source(logical)
    if len(original) != old_bytes or hashlib.sha256(original).hexdigest() != old_sha:
        raise ReportRebuildError("Neotoma country claim retained bytes differ")

    path = _regular_confined_file(repository, name, "current Neotoma country source")
    helper = _regular_confined_file(
        repository, _CURRENT_CLAIM_OWNER, "current Neotoma country claim owner"
    )
    try:
        with (
            BoundedInputTree(
                path.parent, max_bytes=current_bytes, max_files=1, selected=path.name
            ) as live_source,
            BoundedInputTree(
                helper.parent,
                max_bytes=_CURRENT_CLAIM_OWNER_BYTES,
                max_files=1,
                selected=helper.name,
            ) as live_owner,
        ):
            if (
                hashlib.sha256(live_source.read(path)).hexdigest() != current_sha
                or hashlib.sha256(live_owner.read(helper)).hexdigest()
                != _CURRENT_CLAIM_OWNER_SHA256
            ):
                raise ReportRebuildError(
                    "Reviewed live Neotoma country source bytes differ"
                )
            source_buffer.fresh()
            live_source.validate()
            live_owner.validate()
    except ValueError as error:
        raise ReportRebuildError(
            "Live Neotoma country source must remain a stable ordinary file"
        ) from error

    return {
        "classification": "neotoma_country_claim_historical_transport",
        "path": name,
        "original_member": logical,
        "historical_source_epoch": original_epoch,
        "retained_source_revision": effective_revision,
        "historical": original_identity,
        "current": {"bytes": current_bytes, "sha256": current_sha},
        "historical_atlas_import_observed": (
            source_buffer.prefix == _ATLAS_CAPTURE and name not in _ATLAS_FOOTPRINT_ONLY
        ),
        "current_execution_claimed": False,
        "historical_callable_execution_claimed": False,
        "numerical_equivalence_claimed": False,
    }
