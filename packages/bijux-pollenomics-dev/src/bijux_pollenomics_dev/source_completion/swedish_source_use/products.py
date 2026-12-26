"""Build source-use review products without publishing restricted inputs."""

from __future__ import annotations

import csv
import io
import json
from typing import Any

from .controlled import run_controlled_export
from .register import UseMatrix


def build_products(matrix: UseMatrix, drafts: dict[str, Any]) -> dict[str, bytes]:
    """Encode the metadata-only matrix and scoped, synthetic export evidence."""
    if not matrix.rows or drafts.get("status") != "drafts_not_sent":
        raise ValueError("An unresolved roster and unsent requests are required")
    fields = tuple(matrix.rows[0])
    if any(tuple(row) != fields for row in matrix.rows):
        raise ValueError("Use-matrix records have inconsistent fields")
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows(matrix.rows)
    receipt, surfaces, _private_result = run_controlled_export()
    receipt["input_revision"] = matrix.summary["source_snapshot_id"]
    receipt["register_sha256"] = matrix.register_sha256
    receipt["support_counts"] = {
        key: matrix.summary[key]
        for key in ("sites", "collection_units", "datasets", "samples", "matrix_rows")
    }
    receipt["units"] = (
        "registered source entities; synthetic internal result is a unitless control"
    )
    receipt["reproduction"] = (
        "Call build_products with the caller-pinned #2112 register and source-qualified unsent drafts."
    )
    return {
        "use-matrix.csv": output.getvalue().encode(),
        "public-export-test.json": (
            json.dumps(receipt, sort_keys=True, indent=2, allow_nan=False) + "\n"
        ).encode(),
        "unsent-source-requests.json": (
            json.dumps(
                drafts, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False
            )
            + "\n"
        ).encode(),
        **{f"controlled-public/{name}": value for name, value in surfaces.items()},
    }
