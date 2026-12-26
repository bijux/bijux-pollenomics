"""The review products retain their scope without publishing private values."""

import csv
import io
import json

from bijux_pollenomics_dev.source_completion.swedish_source_use.products import (
    build_products,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use.register import (
    UseMatrix,
)


def test_product_shapes_and_controlled_public_redaction() -> None:
    rows = ({"source_key": "dataset:1", "permission_status": "not_assessed"},)
    summary = {
        "source_snapshot_id": "sha256:" + "a" * 64,
        "sites": 1,
        "collection_units": 1,
        "datasets": 1,
        "samples": 2,
        "matrix_rows": 1,
    }
    matrix = UseMatrix(rows, summary, "b" * 64)
    products = build_products(matrix, {"status": "drafts_not_sent", "requests": []})
    assert list(
        csv.DictReader(io.StringIO(products["use-matrix.csv"].decode()))
    ) == list(rows)
    receipt = json.loads(products["public-export-test.json"])
    assert receipt["actual_source_permissions_assessed"] is False
    assert receipt["support_counts"]["samples"] == 2
    assert b"864209764" not in products["public-export-test.json"]
    assert all(
        b"864209764" not in content
        for name, content in products.items()
        if name.startswith("controlled-public/")
    )
