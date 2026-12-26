"""Encode request-associated decoded source responses without admitting them."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
import json
from typing import Any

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
