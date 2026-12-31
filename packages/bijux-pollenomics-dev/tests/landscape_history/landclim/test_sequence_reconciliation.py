"""Reconcile the declared workbook counts with both retained Nordic exports."""

from pathlib import Path

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.contributors.sequence_reconciliation import (
    reconcile,
    replay,
)

ROOT = Path(__file__).resolve().parents[5]


def test_full_workbook_and_nordic_sequence_counts() -> None:
    result = replay(ROOT)
    assert (
        result.workbook_rows,
        result.exported_rows,
        result.missing_reported_totals,
    ) == (1128, 223, 1)
    assert [
        (row.sequence, row.reported, len(row.marked)) for row in result.differences
    ] == [
        ("EXHU", 8, 16),
        ("ROGB", 5, 13),
        ("E#275", 3, 16),
        ("E#207", 15, 14),
        ("E#16", 25, 23),
    ]
    exhu, rogb, *_ = result.differences
    assert (exhu.grid, rogb.grid) == ("829", "880")
    assert (exhu.exported_count, rogb.exported_count) == (8, 5)
    assert exhu.minimum_changes == rogb.minimum_changes == 8
    assert exhu.possibly_reassigned == exhu.marked
    assert rogb.possibly_reassigned == rogb.marked


def test_duplicate_or_substituted_nordic_export_refuses() -> None:
    source = (ROOT / "data/landclim/raw/landclim_ii_site_metadata.xlsx").read_bytes()
    csv = (
        ROOT / "data/landclim/normalized/nordic_pollen_site_sequences.csv"
    ).read_bytes()
    geojson = (
        ROOT / "data/landclim/normalized/nordic_pollen_site_sequences.geojson"
    ).read_bytes()
    [record] = [line for line in csv.splitlines() if b"937075:ROGB," in line]
    duplicated = csv + record + b"\n"
    with pytest.raises(ValueError, match="duplicate or ambiguous"):
        reconcile(source, duplicated, geojson)
    with pytest.raises(ValueError, match="identities or counts"):
        reconcile(source, csv, b'{"type":"FeatureCollection","features":[]}')
