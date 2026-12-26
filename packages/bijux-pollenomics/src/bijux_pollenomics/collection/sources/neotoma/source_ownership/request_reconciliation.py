"""Reconcile selected source owners against their own request responses."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from ..client import positive_native_id, validate_neotoma_selected_download
from .request_capture import request_capture
from .selection import reconcile_selected_downloads


def reconcile_request_batches(
    inventory_rows: Sequence[Mapping[str, object]],
    batches: Mapping[int, Sequence[Mapping[str, object]]],
) -> list[dict[str, Any]]:
    """Keep responses with their requests when reconciling selected owners.

    A response is never reassigned to another request merely because it carries
    that request's dataset ID. Conflicting and unresolved occurrences remain in
    the request capture for separate retention; they are not source admission.
    """
    selected = reconcile_selected_downloads(inventory_rows, [])
    expected = {item["dataset_id"] for item in selected if "dataset_id" in item}
    requested = {positive_native_id(identity) for identity in batches}
    if requested != expected:
        raise ValueError("Neotoma request batches differ from selected inventory")
    result = []
    for item in selected:
        if "dataset_id" not in item:
            result.append(item)
            continue
        identity = item["dataset_id"]
        rows = batches[identity]
        capture = request_capture(identity, rows)
        owner = item["expected_owner"]
        reason = (
            item["reason"]
            if owner is None
            else "request_response_" + capture["coverage_status"]
        )
        status = "quarantined"
        if (
            owner is not None
            and capture["coverage_status"] == "matched"
            and not capture["strict_archive_eligible"]
        ):
            reason = "strict_source_identity_unavailable"
        if owner is not None and capture["strict_archive_eligible"]:
            try:
                validate_neotoma_selected_download(
                    dict(rows[0]),
                    expected_dataset_id=owner["dataset_id"],
                    expected_site_id=owner["site_id"],
                    expected_collection_unit_id=owner["collection_unit_id"],
                    expected_dataset_type=owner["dataset_type"],
                    expected_database=owner["database"],
                    allow_outer_only=True,
                    allow_nested_only=True,
                )
            except ValueError as error:
                reason = str(error)
            else:
                status = "accepted"
                paths = capture["occurrences"][0]["observed_identity_paths"]
                reason = (
                    "selected_owner_matches_legacy_outer_only"
                    if paths == ["site.dataset"]
                    else "selected_owner_matches_legacy_nested_only"
                    if paths == ["site.collectionunit.dataset"]
                    else "selected_owner_matches"
                )
        result.append(
            {
                "dataset_id": identity,
                "expected_owner": owner,
                "inventory_rows": item["inventory_rows"],
                "request_capture": capture,
                "status": status,
                "reason": reason,
            }
        )
    return result
