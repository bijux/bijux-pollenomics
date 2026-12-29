"""Resolve native source identities to the selected private lineage records."""

from __future__ import annotations

import json
from typing import Any

from .records import Record


def build(records: list[Record]) -> dict[str, Any]:
    """Index declared source relations without inferring unrecorded contributors."""
    sources: dict[str, dict[str, Any]] = {}
    unresolved: list[dict[str, str]] = []
    for record in records:
        lineage = record.lineage
        authority = lineage.get("source_authority")
        identities: list[dict[str, Any]] = []
        if isinstance(authority, dict):
            for source in authority["plan"]["sources"]:
                scopes = sorted(
                    {
                        (request["data_class"], request["use"], request["purpose"])
                        for grant in authority["authorities"]
                        if (request := grant["request"])["source"] == source
                    }
                )
                if not scopes:
                    raise ValueError("Source identity has no captured use scope")
                identities.append(
                    {
                        **source,
                        "relation": "authorized_local_comparison_input",
                        "use_scopes": [list(scope) for scope in scopes],
                    }
                )
        elif "dataset" in lineage and "source_sha256" in lineage:
            identities.append(
                {
                    "native_key": f"neotoma:dataset:{lineage['dataset']}",
                    "source_snapshot_sha256": lineage["source_sha256"],
                    "relation": "retained_public_native_source",
                    "use_scopes": None,
                }
            )
        if not identities:
            unresolved.append(
                {
                    "result_id": record.result_id,
                    "reason": "native_source_identity_not_established",
                }
            )
            continue
        for identity in identities:
            encoded = json.dumps(identity, sort_keys=True, separators=(",", ":"))
            entry = sources.setdefault(encoded, {"source": identity, "results": []})
            entry["results"].append(
                {
                    "result_id": record.result_id,
                    "mark_id": record.mark_id,
                    "layer": record.layer,
                    "status": record.status,
                    "reason": record.scope if record.value is None else None,
                }
            )
    return {
        "schema": "swedish-selected-lineage-reverse.v1",
        "coverage": "selected_private_records_only",
        "sources": [sources[key] for key in sorted(sources)],
        "unresolved": unresolved,
    }


def lookup(index: dict[str, Any], native_key: str) -> dict[str, Any]:
    """Query an independently verified index; an unmatched key is unresolved."""
    if not native_key or native_key != native_key.strip():
        raise ValueError("Native source key must be nonempty and canonical")
    matches = [
        entry
        for entry in index["sources"]
        if entry["source"]["native_key"] == native_key
    ]
    return {
        "status": "selected_relations" if matches else "unresolved",
        "matches": matches,
    }
