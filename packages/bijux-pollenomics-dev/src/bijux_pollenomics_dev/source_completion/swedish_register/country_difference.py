"""Compare frozen source-query membership with recorded country assignment."""

from __future__ import annotations

import argparse
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path
from typing import Any

import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]
import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]

from .artifacts import new_artifact
from .coverage import coverage

FIELDS = (
    "source_partition",
    "site_id",
    "source_site_id",
    "source_name",
    "relation",
    "country_code",
    "country_decision_method",
    "country_decision_status",
    "country_ambiguity_reason",
    "boundary_version",
    "source_geopolitical",
    "collection_units",
    "datasets",
    "samples",
    "query_captured_at",
    "source_snapshot",
    "query_sha256",
    "query_membership_sha256",
    "availability_sha256",
    "screen_sha256",
    "register_sha256",
    "interpretation",
)


def difference(table: pa.Table, register_sha256: str) -> list[dict[str, Any]]:
    """Return both sides of the captured-query/assigned-country difference."""
    coverage(table)
    meta = json.loads(table.schema.metadata[b"bijux.source_register"])
    rows = table.to_pylist()
    counts = {
        kind: Counter(row["site_id"] for row in rows if row["entity_kind"] == kind)
        for kind in ("collection_unit", "dataset", "sample")
    }
    output = []
    for row in rows:
        if row["entity_kind"] != "site":
            continue
        assigned = row["country_code"] == "SE"
        queried = row["query_member"]
        if assigned == queried:
            continue
        name = row["source_name"]
        if isinstance(name, str) and name.lstrip().startswith(("=", "+", "-", "@")):
            raise ValueError("Source name is unsafe for a spreadsheet CSV")
        output.append(
            {
                "source_partition": row["source_partition"],
                "site_id": row["site_id"],
                "source_site_id": row["source_site_id"],
                "source_name": name,
                "relation": "assigned_only" if assigned else "query_only",
                "country_code": row["country_code"],
                "country_decision_method": row["country_decision_method"],
                "country_decision_status": row["country_decision_status"],
                "country_ambiguity_reason": row["country_ambiguity_reason"],
                "boundary_version": row["boundary_version"],
                "source_geopolitical": json.dumps(
                    row["source_geopolitical"], ensure_ascii=False
                ),
                "collection_units": counts["collection_unit"][row["site_id"]],
                "datasets": counts["dataset"][row["site_id"]],
                "samples": counts["sample"][row["site_id"]],
                "query_captured_at": meta["query_captured_at"],
                "source_snapshot": meta["source_snapshot"],
                "query_sha256": meta["query_sha256"],
                "query_membership_sha256": meta.get("query_membership_sha256"),
                "availability_sha256": meta.get("availability_sha256"),
                "screen_sha256": meta["screen_sha256"],
                "register_sha256": register_sha256,
                "interpretation": "Captured query membership does not establish geography or physical-site identity.",
            }
        )
    return sorted(output, key=lambda row: row["source_site_id"])


def write_difference(
    repository: Path, source: Path, source_sha256: str, output: Path
) -> int:
    """Write a new confined CSV derived from identified register bytes."""
    raw = source.read_bytes()
    if hashlib.sha256(raw).hexdigest() != source_sha256:
        raise ValueError("Register bytes differ from their expected identity")
    rows = difference(pq.read_table(pa.BufferReader(raw)), source_sha256)
    for row in rows:
        if any(
            isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@"))
            for value in row.values()
        ):
            raise ValueError("Register value is unsafe for a spreadsheet CSV")
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    with new_artifact(repository, output, ".csv") as handle:
        handle.write(stream.getvalue().encode("utf-8"))
    return len(rows)


def main() -> None:
    """Write the query and country-assignment comparison."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--input-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(write_difference(args.repository, args.input, args.input_sha256, args.output))


if __name__ == "__main__":
    main()
