from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from bijux_pollenomics.collection.sources.landclim.study_inventory import (
    LandClimStudyInventoryRefusal,
    read_landclim_study_inventory,
)
from bijux_pollenomics.collection.sources.landclim.study_inventory.contracts import (
    StudyMetadataRecord,
    StudyMetadataValue,
    _mint_inventory,
)
from bijux_pollenomics.collection.sources.landclim.study_inventory.window_evidence import (
    bind_exported_window_evidence,
)


def _row(name: str, total: str | None, flag: str | None = "B") -> StudyMetadataRecord:
    values = tuple(
        StudyMetadataValue(column, "text" if value is not None else "null", value, None)
        for column, value in (("csvfilename", name), ("nTWs", total), ("0-100", flag))
    )
    return StudyMetadataRecord(
        worksheet_row=2, source_locator="workbook!2", values=values
    )


def _inventory(*rows: StudyMetadataRecord):
    return _mint_inventory(
        receipt_sha256="a" * 64,
        workbook_sha256="b" * 64,
        dataset_doi="source",
        sheet_name="sheet",
        header=(),
        records=rows,
    )


def _export(*items: tuple[str, int]) -> bytes:
    return json.dumps(
        {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {"record_id": name, "record_count": count},
                }
                for name, count in items
            ],
        }
    ).encode()


def test_missing_total_and_flags_remain_unknown_and_count_is_preserved() -> None:
    result = bind_exported_window_evidence(
        _inventory(_row("A", None, None)), _export(("937075:A", 1))
    )
    [row] = result.sequences
    assert row.reported_total is None
    assert row.exported_record_count == 1
    assert row.marked_window_count == 0
    assert all(flag is None for _, flag in row.window_flags)


def test_independent_source_and_export_counts_are_not_reconciled() -> None:
    [row] = bind_exported_window_evidence(
        _inventory(_row("A", "8")), _export(("937075:A", 5))
    ).sequences
    assert (row.reported_total, row.marked_window_count, row.exported_record_count) == (
        "8",
        1,
        5,
    )


@pytest.mark.parametrize(
    "mode",
    [
        "duplicate-source",
        "duplicate-export",
        "missing-source",
        "invalid-flag",
        "invalid-count",
    ],
)
def test_ambiguous_or_malformed_bindings_are_refused(mode: str) -> None:
    row = _row("A", "1", "?" if mode == "invalid-flag" else "B")
    inventory = (
        _inventory(row, replace(row, worksheet_row=3))
        if mode == "duplicate-source"
        else _inventory(row)
    )
    name = "937075:missing" if mode == "missing-source" else "937075:A"
    count = -1 if mode == "invalid-count" else 1
    items = (
        ((name, count), (name, count))
        if mode == "duplicate-export"
        else ((name, count),)
    )
    with pytest.raises(LandClimStudyInventoryRefusal):
        bind_exported_window_evidence(inventory, _export(*items))


def test_retained_exported_sequences_preserve_both_fields() -> None:
    source = os.environ.get("BIJUX_LANDCLIM_WINDOW_SOURCE")
    if not source:
        pytest.skip(
            "set BIJUX_LANDCLIM_WINDOW_SOURCE to verified retained source snapshot"
        )
    root = Path(source)
    inventory = read_landclim_study_inventory(
        root / "source", predecessor_receipt=root / "predecessor.json"
    )
    result = bind_exported_window_evidence(
        inventory, (root / "nordic.geojson").read_bytes()
    )
    assert len(result.sequences) == 223
    assert (
        result.workbook_sha256
        == "2d4a0cf1401e36c2606f7761cecc85c4bbc15272460c2a4926cb1702d4565ebb"
    )
    rows = {row.record_id: row for row in result.sequences}
    for key, total, marked, source_row in (
        ("EXHU", "8", 16, 983),
        ("ROGB", "5", 13, 1026),
    ):
        row = rows[f"937075:{key}"]
        assert (
            row.reported_total,
            row.marked_window_count,
            row.exported_record_count,
        ) == (total, marked, int(total))
        assert row.source_locator.endswith(f"!{source_row}")


def test_retained_missing_total_and_duplicate_workbook_identity() -> None:
    source = os.environ.get("BIJUX_LANDCLIM_WINDOW_SOURCE")
    if not source:
        pytest.skip(
            "set BIJUX_LANDCLIM_WINDOW_SOURCE to verified retained source snapshot"
        )
    root = Path(source)
    inventory = read_landclim_study_inventory(
        root / "source", predecessor_receipt=root / "predecessor.json"
    )
    [row] = bind_exported_window_evidence(
        inventory, _export(("937075:COOL69B", 1))
    ).sequences
    assert row.reported_total is None
    assert row.source_locator.endswith("!587")
    with pytest.raises(LandClimStudyInventoryRefusal, match="unique workbook row"):
        bind_exported_window_evidence(inventory, _export(("937075:LAILLY", 3)))
