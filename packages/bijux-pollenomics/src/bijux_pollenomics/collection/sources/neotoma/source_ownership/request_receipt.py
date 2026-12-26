"""Bind selected owners, response occurrences and the strict source archive."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from hashlib import sha256
from typing import Any

from ..client import decode_neotoma_json_object, positive_native_id
from .request_reconciliation import reconcile_request_batches
from .response_archive import decode_responses
from .selection import reconcile_selected_downloads


def build_request_receipt(
    inventory_bytes: bytes,
    manifest_bytes: bytes,
    responses_bytes: bytes,
    archived_downloads: Sequence[Mapping[str, object]],
) -> dict[str, Any]:
    """Recompute correspondence without treating conflicted responses as rows.

    The strict archive retains rows with valid native source identities in request order.
    The response archive retains every other batch, including empty ones.
    The caller must validate strict archive members and independently bind the
    resulting receipt to its source authority. The hashes bind decoded retained
    material; they do not authenticate HTTP acquisition.
    """
    inventory = decode_neotoma_json_object(inventory_bytes)
    manifest = decode_neotoma_json_object(manifest_bytes)
    inventory_digest = sha256(inventory_bytes).hexdigest()
    if manifest.get("request_bound_archive") != "neotoma-request-bound.v2":
        raise ValueError("Neotoma strict archive is not request-bound v2")
    if manifest.get("selected_inventory_sha256") != inventory_digest:
        raise ValueError("Neotoma selected inventory digest differs")
    if manifest.get("request_response_sha256") != sha256(responses_bytes).hexdigest():
        raise ValueError("Neotoma request response archive digest differs")
    retained = inventory.get("retained_rows")
    if not isinstance(retained, list) or any(
        not isinstance(row, dict) for row in retained
    ):
        raise ValueError("Neotoma selected inventory rows are unavailable")
    selected = reconcile_selected_downloads(retained, [])
    requested = sorted(item["dataset_id"] for item in selected if "dataset_id" in item)
    if type(inventory.get("retained_dataset_count")) is not int or inventory[
        "retained_dataset_count"
    ] != len(requested):
        raise ValueError("Neotoma selected inventory population differs")
    declared = manifest.get("requested_dataset_ids")
    if not isinstance(declared, list):
        raise ValueError("Neotoma strict archive request population differs")
    archivable = [positive_native_id(value) for value in declared]
    if (
        archivable != sorted(set(archivable))
        or not set(archivable).issubset(requested)
        or len(archived_downloads) != len(archivable)
    ):
        raise ValueError("Neotoma strict archive request population differs")
    exceptions = sorted(set(requested) - set(archivable))
    batches = decode_responses(responses_bytes, requested_dataset_ids=exceptions)
    batches.update(
        {
            identity: [dict(row)]
            for identity, row in zip(archivable, archived_downloads, strict=True)
        }
    )
    outcomes = reconcile_request_batches(retained, batches)
    matched = [
        item["dataset_id"]
        for item in outcomes
        if "dataset_id" in item and item["request_capture"]["strict_archive_eligible"]
    ]
    if matched != archivable:
        raise ValueError("Neotoma strict archive differs from request responses")
    return {
        "schema_version": "neotoma-request-bound-dispositions.v2",
        "selected_inventory_sha256": inventory_digest,
        "download_manifest_sha256": sha256(manifest_bytes).hexdigest(),
        "response_archive_sha256": sha256(responses_bytes).hexdigest(),
        "selected_dataset_count": len(requested),
        "archived_dataset_count": len(archivable),
        "accepted_dataset_count": sum(
            item["status"] == "accepted" for item in outcomes
        ),
        "dispositions": outcomes,
    }


def request_bound_part_count(manifest: Mapping[str, object], max_parts: int) -> int:
    """Validate v2 part cardinality without relaxing frozen-archive rules."""
    if manifest.get("request_bound_archive") != "neotoma-request-bound.v2":
        raise ValueError("Raw archive is not request-bound v2")
    count, rows, size = (
        manifest.get("part_count"),
        manifest.get("row_count"),
        manifest.get("rows_per_part"),
    )
    if (
        type(count) is not int
        or type(rows) is not int
        or type(size) is not int
        or count < 0
        or rows < 0
        or size <= 0
        or count > max_parts
        or count != (rows + size - 1) // size
    ):
        raise ValueError("Request-bound raw part count differs from row count")
    return count
