"""Retain bounded textual coastal leads without assigning receptor identity."""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from typing import Any

import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]
import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]

from .artifacts import new_artifact
from .capture import RELATIONAL, _read_object, _surface
from .coverage import coverage
from .model import _index

PREDICATE = r"\b(marine|estuar|coast|lagoon|brackish|sea\b)"


def coastal_leads(
    repository: Path, register_path: Path, register_sha256: str
) -> dict[str, Any]:
    """Screen literal native payloads within the selected register only."""
    register_raw = register_path.read_bytes()
    if hashlib.sha256(register_raw).hexdigest() != register_sha256:
        raise ValueError("Register bytes differ from their declared identity")
    table = pq.read_table(pa.BufferReader(register_raw))
    summary = coverage(table)
    metadata = summary["provenance"]
    manifest, manifest_raw = _read_object(repository / RELATIONAL / "manifest.json")
    if (
        hashlib.sha256(manifest_raw).hexdigest()
        != metadata["relational_manifest_sha256"]
    ):
        raise ValueError("Register and relational source differ")
    sites = _index(_surface(repository, manifest, "sites"), "site_id")
    units = _index(
        _surface(repository, manifest, "collection_units"), "collection_unit_id"
    )
    selected = table.to_pylist()
    site_ids = {row["site_id"] for row in selected if row["entity_kind"] == "site"}
    unit_owners = {
        row["collection_unit_id"]: row["site_id"]
        for row in selected
        if row["entity_kind"] == "collection_unit"
    }
    unit_ids = set(unit_owners)
    if not site_ids <= sites.keys() or not unit_ids <= units.keys():
        raise ValueError("Source register owners are missing")
    cases: dict[str, list[str]] = {}
    environment_counts: Counter[str] = Counter()
    for unit_id in sorted(unit_ids):
        unit = units[unit_id]
        site_id = unit["site_id"]
        if site_id not in site_ids or unit_owners[unit_id] != site_id:
            raise ValueError("Collection unit is outside the selected sites")
        site_payload = sites[site_id]["source_payload"]
        unit_payload = unit["source_payload"]
        environment = unit_payload.get("depositionalenvironment")
        environment_counts[
            environment
            if isinstance(environment, str) and environment
            else "unavailable"
        ] += 1
        source_text = json.dumps([site_payload, unit_payload], ensure_ascii=False)
        if re.search(PREDICATE, source_text, flags=re.IGNORECASE):
            cases.setdefault(site_id, []).append(unit_id)
    return {
        "schema_version": "swedish-coastal-source-leads.v1",
        "source_snapshot": metadata["source_snapshot"],
        "relational_manifest_sha256": metadata["relational_manifest_sha256"],
        "register_sha256": register_sha256,
        "search_predicate": PREDICATE,
        "search_fields": ["site.source_payload", "collection_unit.source_payload"],
        "selected_site_count": len(site_ids),
        "selected_unit_count": len(unit_ids),
        "source_environment_counts": dict(sorted(environment_counts.items())),
        "leads": [
            {
                "site_id": site,
                "source_site_id": sites[site]["source_site_id"],
                "source_name": sites[site]["source_payload"].get("sitename"),
                "matching_units": [
                    {
                        "collection_unit_id": unit_id,
                        "source_depositional_environment": units[unit_id][
                            "source_payload"
                        ].get("depositionalenvironment"),
                    }
                    for unit_id in sorted(units_)
                ],
                "receptor_status": "unresolved",
                "rights_status": "unassessed",
            }
            for site, units_ in sorted(cases.items())
        ],
        "scope": "Textual leads from the retained source frame only; no marine receptor, independent core, additional counts, permission or national completeness is inferred.",
    }


def main() -> None:
    """Write the bounded coastal metadata leads."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--register", type=Path, required=True)
    parser.add_argument("--register-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = coastal_leads(args.repository, args.register, args.register_sha256)
    data = (json.dumps(result, indent=2, sort_keys=True) + "\n").encode()
    with new_artifact(args.repository, args.output, ".json") as handle:
        handle.write(data)


if __name__ == "__main__":
    main()
