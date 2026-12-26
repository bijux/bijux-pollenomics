"""Compare recorded source identities across two register artifacts."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]
import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]

from .artifacts import new_artifact
from .coverage import ENTITY_KEY, coverage


def membership_digest(values: set[str]) -> str:
    """Hash sorted native keys with an unambiguous canonical JSON encoding."""
    raw = json.dumps(sorted(values), ensure_ascii=False, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()


def compare(before: pa.Table, after: pa.Table) -> dict[str, Any]:
    """Compare recorded keys and owners without asserting physical continuity."""
    coverage(before)
    coverage(after)
    before_meta = json.loads(before.schema.metadata[b"bijux.source_register"])
    after_meta = json.loads(after.schema.metadata[b"bijux.source_register"])
    left_rows = before.to_pylist()
    right_rows = after.to_pylist()
    partitions = {}
    for kind, id_field in ENTITY_KEY.items():
        left = {row[id_field]: row for row in left_rows if row["entity_kind"] == kind}
        right = {row[id_field]: row for row in right_rows if row["entity_kind"] == kind}
        left_ids, right_ids = set(left), set(right)
        shared = left_ids & right_ids
        changes = []
        fields = (
            (
                "site_id",
                "collection_unit_id",
                "dataset_id",
                "screen_status",
                "lra_admission_status",
                "reason_codes",
                "owned_comparable_age_claim_ids",
            )
            if kind == "sample"
            else ("site_id", "collection_unit_id")
            if kind == "dataset"
            else ("site_id",)
            if kind == "collection_unit"
            else (
                "country_code",
                "query_member",
                "country_decision_method",
                "country_decision_status",
                "country_ambiguity_reason",
                "boundary_version",
                "source_name",
                "source_geopolitical",
            )
        )
        fields = ("source_partition", *fields)
        for key in sorted(shared):
            changed = [
                field for field in fields if left[key][field] != right[key][field]
            ]
            if changed:
                changes.append({"id": key, "fields": changed})
        partitions[kind] = {
            "before_count": len(left_ids),
            "after_count": len(right_ids),
            "before_membership_sha256": membership_digest(left_ids),
            "after_membership_sha256": membership_digest(right_ids),
            "added": sorted(right_ids - left_ids),
            "withdrawn": sorted(left_ids - right_ids),
            "recorded_changes": changes,
        }
    return {
        "schema_version": "swedish-register-delta.v1",
        "before_source_snapshot": before_meta["source_snapshot"],
        "after_source_snapshot": after_meta["source_snapshot"],
        "before_query_sha256": before_meta["query_sha256"],
        "after_query_sha256": after_meta["query_sha256"],
        "partitions": partitions,
        "not_assessed": [
            "source_label_sweden",
            "source_owner_disposition",
            "current_lra_admission_status",
            "sample_age_changes",
            "taxonomy_changes",
            "physical_identity",
            "source_rights",
            "dependent_figures_and_analyses",
        ],
        "scope": "Reported native identifiers and recorded fields only; shared IDs do not prove physical identity or scientific equivalence.",
    }


def write_delta(
    repository: Path,
    before: Path,
    before_sha256: str,
    after: Path,
    after_sha256: str,
    output: Path,
) -> None:
    """Compare identified artifact bytes and write a new confined receipt."""
    before_raw, after_raw = before.read_bytes(), after.read_bytes()
    if (
        hashlib.sha256(before_raw).hexdigest() != before_sha256
        or hashlib.sha256(after_raw).hexdigest() != after_sha256
    ):
        raise ValueError("Register inputs differ from their expected identities")
    result = compare(
        pq.read_table(pa.BufferReader(before_raw)),
        pq.read_table(pa.BufferReader(after_raw)),
    )
    result["before_register_sha256"] = before_sha256
    result["after_register_sha256"] = after_sha256
    with new_artifact(repository, output, ".json") as handle:
        handle.write((json.dumps(result, sort_keys=True, indent=2) + "\n").encode())


def main() -> None:
    """Compare two source-register releases."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--before-sha256", required=True)
    parser.add_argument("--after", type=Path, required=True)
    parser.add_argument("--after-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    write_delta(
        args.repository,
        args.before,
        args.before_sha256,
        args.after,
        args.after_sha256,
        args.output,
    )


if __name__ == "__main__":
    main()
