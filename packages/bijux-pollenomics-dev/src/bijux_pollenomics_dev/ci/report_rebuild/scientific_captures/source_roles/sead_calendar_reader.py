"""Admit the fixed historical calendar reader at its captured source boundary."""

from __future__ import annotations

import hashlib

_READER = (
    "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra/"
    "materialization/sead/reading.py"
)
_CAPTURE_SHA256 = "a123991c4e4486a0a30f1de713ea4830152dcca659f91ae1424a8c3f38c68b3d"
_ORIGINAL = b"        raw, expected_identity=expected_identity\n"
_HISTORICAL = b"        raw, expected_identity=expected_identity, historical_calendar_replay=True\n"


def historical_calendar_reader_matches(
    name: str, captured: bytes, current: bytes
) -> bool:
    """Accept only the pinned reader with its admitted historical replay keyword."""
    return (
        name == _READER
        and hashlib.sha256(captured).hexdigest() == _CAPTURE_SHA256
        and captured.count(_ORIGINAL) == 1
        and current == captured.replace(_ORIGINAL, _HISTORICAL, 1)
    )
