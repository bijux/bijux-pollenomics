"""Separate retained request evidence from a newly declared execution lock."""

from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
from typing import Any

from ....core.filesystem import read_regular_file
from .validation import validate_request


@dataclass(frozen=True)
class LockCustody:
    """Verified historical request and a separately validated current request.

    A current lock is a declared input, not proof that installed packages match it.
    The execution product records the observed code and runtime separately.
    """

    historical_request_sha256: str
    historical_lock_sha256: str
    current_lock_sha256: str
    current_request_json: str

    def current_request(self) -> dict[str, Any]:
        return json.loads(self.current_request_json)


def _retained_request(
    historical: Mapping[str, object], *, root: Path, archived_lock: Path
) -> dict[str, Any]:
    retained = json.loads(json.dumps(dict(historical), allow_nan=False))
    rows = [row for row in retained["evidence"] if row["role"] == "dependency_lock"]
    if len(rows) != 1 or rows[0]["path"] != "uv.lock":
        raise ValueError("Historical request must declare exactly one root uv.lock")
    archive = archived_lock if archived_lock.is_absolute() else root / archived_lock
    relative = archive.relative_to(root)
    if not archive.resolve().is_relative_to(root):
        raise ValueError("Historical lock must be inside the input root")
    rows[0]["path"] = relative.as_posix()
    return retained


def validate_historical_request(
    historical: Mapping[str, object], *, input_root: Path, archived_lock: Path
) -> None:
    """Check frozen evidence against its retained lock without declaring execution."""
    root = input_root.resolve()
    retained = _retained_request(historical, root=root, archived_lock=archived_lock)
    validate_request(retained, input_root=root)


def prepare_current_request(
    historical: Mapping[str, object], *, input_root: Path, archived_lock: Path
) -> LockCustody:
    """Validate retained inputs against an archived lock and bind a new request.

    The original payload remains unchanged. The archive must be a regular file
    within the input tree and match the digest declared by the retained request.
    Validation uses a temporary in-memory locator substitution only; the original
    request hash and archive digest remain separate from the new request identity.
    """
    root = input_root.resolve()
    original = json.loads(json.dumps(dict(historical), allow_nan=False))
    historical_json = json.dumps(original, sort_keys=True, separators=(",", ":"))
    rows = [row for row in original["evidence"] if row["role"] == "dependency_lock"]
    retained = _retained_request(original, root=root, archived_lock=archived_lock)
    validate_request(retained, input_root=root)
    current_lock = read_regular_file(root / "uv.lock", max_bytes=8 * 1024 * 1024)
    current_digest = hashlib.sha256(current_lock).hexdigest()
    current = deepcopy(original)
    next(row for row in current["evidence"] if row["role"] == "dependency_lock")[
        "sha256"
    ] = current_digest
    validated = validate_request(current, input_root=root)
    # Both locators must still identify the same bytes after the two checks.
    # This detects persistent changes; it is not an atomic snapshot or ABA guard.
    validate_request(retained, input_root=root)
    validate_request(current, input_root=root)
    return LockCustody(
        historical_request_sha256=hashlib.sha256(historical_json.encode()).hexdigest(),
        historical_lock_sha256=rows[0]["sha256"],
        current_lock_sha256=current_digest,
        current_request_json=validated.canonical_json,
    )
