"""Reconcile the separate retained English analytical refusal populations."""

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]


def test_retained_distinct_english_populations_reconcile() -> None:
    first = ROOT / "reports/science/english-analytical-love"
    report = json.loads((first / "report.json").read_text())
    with (first / "cover-diagnostics.csv").open(newline="") as f:
        rings = list(csv.DictReader(f))
    with (first / "folds.csv").open(newline="") as f:
        folds = list(csv.DictReader(f))
    assert len(rings) == report["local_cover_ring_rows"] == 54
    assert (
        sum(int(row["negative_taxa"]) > 0 for row in rings)
        == report["ring_rows_with_negative_cover"]
        == 54
    )
    assert (
        sum(int(row["above_one_taxa"]) > 0 for row in rings)
        == report["ring_rows_with_cover_above_one"]
        == 19
    )
    assert (
        sum(int(row["zero_local_positive_regional_taxa"]) for row in rings)
        == report["zero_local_positive_regional_taxon_cells"]
        == 134
    )
    assert len(folds) == report["requested_folds"] == 15
    assert all(
        row["status"] == "refused" and row["reason_code"] == "invalid_composition"
        for row in folds
    )
    path = (
        ROOT
        / "docs/report/pollen-reconstruction/author-lra-constrained/analytical-diagnostics/report.json"
    )
    other = json.loads(path.read_text())
    rows = other["ring_dispositions"]
    assert len(other["taxa"]) == 30 and len(rows) == 78
    assert sum(row["negative_taxon_count"] for row in rows) == 605
    assert sum(row["above_one_taxon_count"] for row in rows) == 29
    assert all(
        row["negative_taxon_count"] > 0 and row["status"] == "invalid_composition"
        for row in rows
    )
