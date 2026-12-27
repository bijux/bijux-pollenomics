"""Project collection methods from the exact licensed metadata source bytes."""

from __future__ import annotations

from hashlib import sha256
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.source_evidence import NeotomaEvidence
from bijux_pollenomics.collection.sources.neotoma.source_ownership.native_dataset import (
    native_dataset,
)
from bijux_pollenomics.core.filesystem import read_regular_file

from ..pollen_count_balance.access import CountAccess
from ..swedish_source_use.neotoma_json import decode_neotoma_source
from ..swedish_source_use.neotoma_public import _dataset_response, _same_native_value
from .access import checked_projection

FIELDS = (
    "collectiondevice",
    "collunittype",
    "collectionunit",
    "handle",
    "notes",
    "colldate",
)


def method_fields(site: dict[str, Any], identity: int) -> dict[str, Any]:
    """Select literal method fields and owners, excluding geography and observations."""
    unit, dataset = site.get("collectionunit"), native_dataset(site)
    if not isinstance(unit, dict) or not isinstance(dataset, dict):
        raise ValueError("Native repeat method owners are unavailable")
    owners = (
        site.get("siteid"),
        unit.get("collectionunitid"),
        dataset.get("datasetid"),
    )
    if (
        any(type(value) is not int or value <= 0 for value in owners)
        or owners[2] != identity
    ):
        raise ValueError("Native repeat method owners differ")
    values = {field: unit[field] for field in FIELDS if field in unit}
    if any(
        value is not None and not isinstance(value, str) for value in values.values()
    ):
        raise ValueError("Collection methods must be literal source text or null")
    return {
        "site_id": owners[0],
        "collection_unit_id": owners[1],
        "dataset_id": identity,
        "values": values,
        "field_presence": {field: field in unit for field in FIELDS},
    }


def collect_method_fields(
    evidence: NeotomaEvidence, access: CountAccess, selected: set[str]
) -> dict[str, dict[str, Any]]:
    """Use evaluated metadata rights, then verify each additional field's source.

    Metadata authority covers the named source/class/purpose, not arbitrary
    coordinates, counts or another dataset. Current fields must match the
    retained edition; historical fields must be in the exact licensed part.
    This projection neither creates a licence nor authenticates source methods.
    """
    evidence.assert_unchanged()
    access.assert_unchanged()
    snapshot = evidence.manifest()["source_snapshot_id"]
    approved = {}
    output = {key: {"status": "metadata_not_granted"} for key in selected}
    for key in selected:
        identity = int(key.rsplit(":", 1)[1])
        if identity in access.metadata:
            result = access.metadata[identity]
            checked_projection(
                result, native_key=key, snapshot=snapshot, data_classes=("metadata",)
            )
            approved[identity] = result.plan.sources[0]
    captured = {sha256(raw).hexdigest(): raw for _path, raw in access.files}
    seen = set()
    for name, digest in evidence.raw_files:
        if not name.startswith("part-") or not name.endswith(".json"):
            continue
        raw = read_regular_file(evidence.raw_root / name, max_bytes=128 * 1024 * 1024)
        if sha256(raw).hexdigest() != digest:
            raise ValueError("Repeat method source part changed")
        for row in decode_neotoma_source(raw)["rows"]:
            site = row["site"]
            dataset = native_dataset(site)
            native_id = dataset.get("datasetid") if isinstance(dataset, dict) else None
            if type(native_id) is not int or native_id not in approved:
                continue
            identity = int(native_id)
            if identity in seen:
                raise ValueError("Repeat method source dataset is duplicated")
            seen.add(identity)
            source = approved[identity]
            original = method_fields(site, identity)
            if source.evidence_sha256 == digest:
                status = "licensed_retained_method_fields"
            elif source.evidence_sha256 in captured:
                public = captured[source.evidence_sha256]
                _dataset_response(public, identity)
                current_site = decode_neotoma_source(public)["data"][0]["site"]
                if not _same_native_value(
                    original, method_fields(current_site, identity)
                ):
                    output[source.native_key] = {
                        "status": "current_method_fields_differ"
                    }
                    continue
                status = "matched_current_method_fields"
            else:
                output[source.native_key] = {
                    "status": "metadata_evidence_not_in_transaction"
                }
                continue
            output[source.native_key] = {
                **original,
                "status": status,
                "source_snapshot": snapshot,
                "metadata_evidence_sha256": source.evidence_sha256,
                "retained_part_sha256": digest,
                "scope": "private source-method metadata; no physical core, aliquot or transcription identity established",
            }
    if seen != approved.keys():
        raise ValueError("Repeat method source does not cover the approved roster")
    evidence.assert_unchanged()
    access.assert_unchanged()
    return output
