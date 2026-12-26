"""Bind decoded download occurrences to requests without asserting source identity."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from hashlib import sha256
import json
from typing import Any

from ..client import positive_native_id


def _has_strict_source_identity(row: Mapping[str, object]) -> bool:
    """Require native site, unit and source dataset IDs for the strict archive."""
    site = row.get("site")
    if not isinstance(site, Mapping):
        return False
    unit = site.get("collectionunit")
    if not isinstance(unit, Mapping):
        return False
    dataset = unit.get("dataset") if "dataset" in unit else site.get("dataset")
    if not isinstance(dataset, Mapping):
        return False
    try:
        for value in (
            site.get("siteid"),
            unit.get("collectionunitid"),
            dataset.get("datasetid"),
        ):
            positive_native_id(value)
    except ValueError:
        return False
    return True


def request_capture(
    requested_dataset_id: int, rows: Sequence[Mapping[str, object]]
) -> dict[str, Any]:
    """Describe all decoded response rows and their relation to one request.

    Digests bind canonical decoded JSON, not HTTP response bytes or source
    authenticity. Each ordinal remains distinct even when payloads repeat.
    Matching identity is not an owner or metadata verification; the observed
    path list shows which metadata paths were present.
    """
    request_id = positive_native_id(requested_dataset_id)
    occurrences = []
    for ordinal, row in enumerate(rows):
        if not isinstance(row, Mapping):
            raise ValueError("Neotoma response occurrence must be an object")
        decoded = dict(row)
        encoded = json.dumps(
            decoded,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
        site = decoded.get("site")
        paths: dict[str, object] = {}
        if isinstance(site, Mapping):
            if "dataset" in site:
                paths["site.dataset"] = site["dataset"]
            unit = site.get("collectionunit")
            if isinstance(unit, Mapping) and "dataset" in unit:
                paths["site.collectionunit.dataset"] = unit["dataset"]
        identities: dict[str, int | None] = {}
        for path, dataset in paths.items():
            try:
                if not isinstance(dataset, Mapping):
                    raise ValueError("Dataset metadata is unavailable")
                identities[path] = positive_native_id(
                    dataset.get("datasetid"), allow_decimal_text=True
                )
            except ValueError:
                identities[path] = None
        known = {value for value in identities.values() if value is not None}
        source_id = next(iter(known)) if len(known) == 1 else None
        relation = (
            "identity_conflicting_paths"
            if len(known) > 1
            else "identity_unresolved"
            if not identities or any(value is None for value in identities.values())
            else "identity_matches_request"
            if source_id == request_id
            else "identity_differs_from_request"
        )
        occurrences.append(
            {
                "ordinal": ordinal,
                "decoded_sha256": sha256(encoded).hexdigest(),
                "source_dataset_id": source_id,
                "identity_paths": identities,
                "observed_identity_paths": sorted(identities),
                "request_relation": relation,
            }
        )
    return {
        "requested_dataset_id": request_id,
        "response_row_count": len(occurrences),
        "strict_archive_eligible": (
            len(occurrences) == 1
            and occurrences[0]["request_relation"] == "identity_matches_request"
            and _has_strict_source_identity(rows[0])
        ),
        "occurrences": occurrences,
        "coverage_status": (
            "matched"
            if len(occurrences) == 1
            and occurrences[0]["request_relation"] == "identity_matches_request"
            else "conflict"
            if len(occurrences) > 1
            or any(
                o["request_relation"]
                in {"identity_conflicting_paths", "identity_differs_from_request"}
                for o in occurrences
            )
            else "unresolved"
        ),
    }


def verify_request_capture(
    receipt: Mapping[str, object], rows: Sequence[Mapping[str, object]]
) -> None:
    """Recompute a receipt from retained decoded response occurrences.

    The caller must bind the receipt itself to its input authority. This check
    does not establish who made a request or when it was made.
    """
    request_id = positive_native_id(receipt.get("requested_dataset_id"))
    if receipt != request_capture(request_id, rows):
        raise ValueError("Neotoma request capture differs from retained response")
