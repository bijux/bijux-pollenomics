"""Recheck a source-owner disposition against both selected source documents."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
import hashlib
from typing import Any

from ..client import decode_neotoma_json_object, positive_native_id
from .selection import reconcile_selected_downloads


def verify_selected_download_receipt(
    inventory_bytes: bytes,
    manifest_bytes: bytes,
    receipt_bytes: bytes,
    downloads: Sequence[Mapping[str, object]],
) -> dict[str, Any]:
    """Refuse a receipt that cannot be independently recomputed from source rows.

    The caller must separately validate the manifest's archive members. This
    comparison binds the receipt to supplied bytes but does not authenticate
    source acquisition, source rights, or an atomic filesystem snapshot.
    """
    inventory = decode_neotoma_json_object(inventory_bytes)
    manifest = decode_neotoma_json_object(manifest_bytes)
    receipt = decode_neotoma_json_object(receipt_bytes)
    marker = manifest.get("selected_inventory_sha256")
    if marker is not None and marker != hashlib.sha256(inventory_bytes).hexdigest():
        raise ValueError("Download manifest selected inventory differs")
    retained = inventory.get("retained_rows")
    if not isinstance(retained, list) or any(
        not isinstance(row, dict) for row in retained
    ):
        raise ValueError("Selected inventory rows are unavailable")
    requested = manifest.get("requested_dataset_ids")
    if not isinstance(requested, list):
        raise ValueError("Download manifest requested IDs are unavailable")
    ids = [positive_native_id(value) for value in requested]
    if ids != sorted(set(ids)):
        raise ValueError("Download manifest requested IDs are not unique and ordered")
    outcomes = reconcile_selected_downloads(retained, downloads)
    identified = [item["dataset_id"] for item in outcomes if "dataset_id" in item]
    if identified != ids or inventory.get("retained_dataset_count") != len(ids):
        raise ValueError("Selected inventory and download request populations differ")
    expected = {
        "schema_version": "neotoma-selected-download-dispositions.v1",
        "selected_inventory_sha256": hashlib.sha256(inventory_bytes).hexdigest(),
        "download_manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "selected_dataset_count": len(ids),
        "download_row_count": len(downloads),
        "accepted_download_count": sum(
            item["status"] == "accepted" for item in outcomes
        ),
        "dispositions": outcomes,
    }
    if receipt != expected:
        raise ValueError("Selected download disposition differs from source evidence")
    return expected
