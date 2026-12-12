"""Reproduce aggregate differences without publishing source workbook records."""

from collections import Counter
import hashlib
import importlib
from io import BytesIO
import os
from pathlib import Path
from typing import Any

import pytest


def _rows(sheet: Any) -> tuple[set[str], dict[str, dict[str, object]]]:
    values = iter(sheet.values)
    header = next(values)
    names = [name for name in header if isinstance(name, str) and name]
    if len(names) != len(set(names)) or "sampleId" not in names:
        raise ValueError("Missing or duplicate column identity")
    result: dict[str, dict[str, object]] = {}
    for row in values:
        record = {
            name: value
            for name, value in zip(header, row, strict=True)
            if name in names
        }
        key = record["sampleId"]
        if key is None and all(value is None for value in record.values()):
            continue
        if type(key) is not str or not key or key in result:
            raise ValueError("Missing or duplicate literal sample ID")
        result[key] = record
    return set(names), result


def test_literal_ids_and_headers_fail_closed() -> None:
    class Sheet:
        values = [("sampleId", "value"), ("x", 1), ("x", 2)]

    with pytest.raises(ValueError, match="duplicate literal"):
        _rows(Sheet())


def test_retained_preprint_tables_when_selected() -> None:
    germanic = os.environ.get("BIJUX_MCCOLL_GERMANIC_V2")
    celtic = os.environ.get("BIJUX_MCCOLL_CELTIC_V3")
    if germanic is None and celtic is None:
        pytest.skip("Retained preprint workbooks not selected")
    if germanic is None or celtic is None:
        raise ValueError("Select both retained preprint workbooks")
    try:
        openpyxl = importlib.import_module("openpyxl")
    except ImportError:
        pytest.fail("Selected workbook replay requires openpyxl 3.1.5")
    sources = (
        (
            Path(germanic),
            "S5.1. Clustered Ancient Samples",
            "b94c214e2b018c0446d718bab910505df3b4fb7ce4cd128c7f021edea2e75bf3",
        ),
        (
            Path(celtic),
            "S1.1. Sample metadata",
            "ea882decc159f2d6d268548f2b1f94a3b08411b145293c7c20e73b302965140b",
        ),
    )
    tables = []
    for path, sheet, expected in sources:
        raw = path.read_bytes()
        assert hashlib.sha256(raw).hexdigest() == expected
        workbook = openpyxl.load_workbook(BytesIO(raw), read_only=True, data_only=True)
        try:
            tables.append(_rows(workbook[sheet]))
        finally:
            workbook.close()
    (first_fields, first), (second_fields, second) = tables
    assert len(first) == len(second) == 4587
    if first.keys() != second.keys():
        raise AssertionError("Literal sample-ID sets differ")
    assert len(first_fields & second_fields) == 32
    assert first_fields - second_fields == {"archGroup"}
    assert not second_fields - first_fields
    y_fields = {"hgYMajor", "ISOGG_minimum", "hgYMinor"}
    differences: Counter[str] = Counter()
    y_ids = set()
    other = []
    for sample in first:
        for field in first_fields & second_fields:
            a, b = first[sample][field], second[sample][field]
            if a != b:
                differences[field] += 1
                if field in y_fields:
                    y_ids.add(sample)
                else:
                    other.append((sample, field, a, b))
    assert len(y_ids) == 574
    assert {field: differences[field] for field in y_fields} == {
        "hgYMajor": 62,
        "ISOGG_minimum": 505,
        "hgYMinor": 568,
    }
    assert len(other) == 5
    assert len({sample for sample, _, _, _ in other}) == 5
    assert all(
        isinstance(a, (int, float))
        and not isinstance(a, bool)
        and isinstance(b, (int, float))
        and not isinstance(b, bool)
        and abs(a - b) < 1e-12
        for _, _, a, b in other
    )
    assert {field for _, field, _, _ in other} <= {
        "dpAvg_all",
        "gpAvg_all",
        "gpAvg_target",
    }
    for rows in (first, second):
        assert (
            sum(row["dataSource"] == "thisPublication" for row in rows.values()) == 578
        )
    for path, _, expected in sources:
        assert hashlib.sha256(path.read_bytes()).hexdigest() == expected
