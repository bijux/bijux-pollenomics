"""Encode request-associated decoded source responses without admitting them."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from hashlib import sha256
import json
from pathlib import Path
import re
from typing import Any

from bijux_pollenomics.core.filesystem import OwnedTreeWriter, read_regular_file

from ..client import decode_neotoma_json_object, positive_native_id
from .request_capture import request_capture, verify_request_capture


def encode_responses(batches: Mapping[int, Sequence[Mapping[str, object]]]) -> bytes:
    """Encode each request and its unmodified decoded response occurrences."""
    entries = []
    for request_id in sorted(batches):
        positive_native_id(request_id)
        rows = [dict(row) for row in batches[request_id]]
        entries.append({"receipt": request_capture(request_id, rows), "rows": rows})
    return json.dumps(
        {"schema": "neotoma-request-responses.v1", "entries": entries},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def decode_responses(
    content: bytes, *, requested_dataset_ids: Sequence[int]
) -> dict[int, list[dict[str, Any]]]:
    """Verify decoded occurrences and their declared request associations.

    The containing archive must independently bind these bytes to an authority.
    Neither this receipt nor its digest authenticates HTTP acquisition.
    """
    expected = [positive_native_id(value) for value in requested_dataset_ids]
    if expected != sorted(set(expected)):
        raise ValueError("Neotoma requested identities are not unique and ordered")
    archive = decode_neotoma_json_object(content)
    if (
        set(archive) != {"schema", "entries"}
        or archive["schema"] != "neotoma-request-responses.v1"
    ):
        raise ValueError("Neotoma request response archive schema differs")
    entries = archive["entries"]
    if not isinstance(entries, list):
        raise ValueError("Neotoma request response entries must be a list")
    batches: dict[int, list[dict[str, Any]]] = {}
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {"receipt", "rows"}:
            raise ValueError("Neotoma request response entry is invalid")
        receipt, rows = entry["receipt"], entry["rows"]
        if (
            not isinstance(receipt, dict)
            or not isinstance(rows, list)
            or any(not isinstance(row, dict) for row in rows)
        ):
            raise ValueError("Neotoma request response entry is invalid")
        identity = positive_native_id(receipt.get("requested_dataset_id"))
        if identity in batches:
            raise ValueError("Neotoma request response identity is duplicated")
        verify_request_capture(receipt, rows)
        batches[identity] = rows
    if list(batches) != sorted(batches):
        raise ValueError("Neotoma request response identities are unordered")
    if list(batches) != expected:
        raise ValueError("Neotoma request response population differs")
    return batches


def write_responses(
    writer: OwnedTreeWriter,
    relative_path: str,
    batches: Mapping[int, Sequence[Mapping[str, object]]],
) -> str:
    """Write decoded occurrences to an exclusively owned tree and return its hash."""
    content = encode_responses(batches)
    writer.write_bytes(relative_path, content)
    return sha256(content).hexdigest()


def read_responses(
    path: Path,
    *,
    expected_sha256: str,
    requested_dataset_ids: Sequence[int],
    max_bytes: int,
) -> dict[int, list[dict[str, Any]]]:
    """Read a bounded response archive bound to a separately held digest."""
    if (
        not isinstance(expected_sha256, str)
        or re.fullmatch(r"[0-9a-f]{64}", expected_sha256) is None
    ):
        raise ValueError("Neotoma response archive digest is invalid")
    content = read_regular_file(path, max_bytes=max_bytes)
    if sha256(content).hexdigest() != expected_sha256:
        raise ValueError("Neotoma response archive digest differs")
    return decode_responses(content, requested_dataset_ids=requested_dataset_ids)
