"""Recheck a source-owner disposition against both selected source documents."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
import hashlib
from pathlib import Path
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
    if marker != hashlib.sha256(inventory_bytes).hexdigest():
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


def read_marked_archive_dispositions(
    raw_archive_root: Path, downloads: Sequence[Mapping[str, object]]
) -> dict[str, Any] | None:
    """Validate new archive ownership evidence; return None for legacy archives.

    Legacy means that the archive has no ownership marker. It is not evidence
    that its selected source owners match, nor an admission of its downloads.
    """
    result, _ = capture_marked_archive_dispositions(raw_archive_root, downloads)
    return result


def capture_marked_archive_dispositions(
    raw_archive_root: Path, downloads: Sequence[Mapping[str, object]]
) -> tuple[dict[str, Any] | None, tuple[tuple[str, str], ...]]:
    """Return validated dispositions and hashes of the exact held source bytes."""
    from bijux_pollenomics.core.filesystem import read_regular_file

    root = Path(raw_archive_root).absolute()
    manifest_bytes = read_regular_file(
        root / "manifest.json", max_bytes=4 * 1024 * 1024
    )
    manifest = decode_neotoma_json_object(manifest_bytes)
    if "selected_inventory_sha256" not in manifest:
        return None, ()
    inventory_bytes = read_regular_file(
        root.parent / "neotoma_pollen_dataset_inventory.json",
        max_bytes=32 * 1024 * 1024,
    )
    receipt_bytes = read_regular_file(
        root.parent / "neotoma_selected_download_dispositions.json",
        max_bytes=32 * 1024 * 1024,
    )
    receipt = decode_neotoma_json_object(receipt_bytes)
    extra_files: tuple[tuple[str, str], ...] = ()
    if receipt.get("schema_version") == "neotoma-request-bound-dispositions.v2":
        from .request_receipt import build_request_receipt

        response_name = "neotoma_selected_request_responses.json"
        response_bytes = read_regular_file(
            root.parent / response_name, max_bytes=512 * 1024 * 1024
        )
        result = build_request_receipt(
            inventory_bytes, manifest_bytes, response_bytes, downloads
        )
        if receipt != result:
            raise ValueError(
                "Selected request disposition differs from source evidence"
            )
        extra_files = ((response_name, hashlib.sha256(response_bytes).hexdigest()),)
    else:
        result = verify_selected_download_receipt(
            inventory_bytes, manifest_bytes, receipt_bytes, downloads
        )
    return result, (
        (
            "neotoma_pollen_dataset_inventory.json",
            hashlib.sha256(inventory_bytes).hexdigest(),
        ),
        (
            "neotoma_selected_download_dispositions.json",
            hashlib.sha256(receipt_bytes).hexdigest(),
        ),
    ) + extra_files


def capture_legacy_archive_dispositions(
    raw_archive_root: Path, downloads: Sequence[Mapping[str, object]]
) -> tuple[dict[str, Any] | None, tuple[tuple[str, str], ...]]:
    """Reconcile a retained inventory if present, without inventing acquisition custody."""
    from bijux_pollenomics.core.filesystem import read_regular_file

    root = Path(raw_archive_root).absolute()
    manifest_bytes = read_regular_file(
        root / "manifest.json", max_bytes=4 * 1024 * 1024
    )
    manifest = decode_neotoma_json_object(manifest_bytes)
    if "selected_inventory_sha256" in manifest:
        raise ValueError("Marked archives require their recorded ownership receipt")
    inventory_path = root.parent / "neotoma_pollen_dataset_inventory.json"
    if not inventory_path.exists() and not inventory_path.is_symlink():
        return None, ()
    inventory_bytes = read_regular_file(inventory_path, max_bytes=32 * 1024 * 1024)
    inventory = decode_neotoma_json_object(inventory_bytes)
    retained, requested = (
        inventory.get("retained_rows"),
        manifest.get("requested_dataset_ids"),
    )
    if not isinstance(retained, list) or any(
        not isinstance(row, dict) for row in retained
    ):
        raise ValueError("Legacy selected inventory rows are unavailable")
    if not isinstance(requested, list):
        raise ValueError("Legacy requested dataset identities are unavailable")
    ids = [positive_native_id(value) for value in requested]
    if ids != sorted(set(ids)):
        raise ValueError("Legacy requested dataset identities are ambiguous")
    outcomes = reconcile_selected_downloads(retained, downloads)
    identified = [item["dataset_id"] for item in outcomes if "dataset_id" in item]
    if identified != ids or inventory.get("retained_dataset_count") != len(ids):
        raise ValueError("Legacy selected inventory and downloads differ")
    digest = hashlib.sha256(inventory_bytes).hexdigest()
    return {"status": "legacy_local_reconciliation", "dispositions": outcomes}, (
        ("neotoma_pollen_dataset_inventory.json", digest),
    )
