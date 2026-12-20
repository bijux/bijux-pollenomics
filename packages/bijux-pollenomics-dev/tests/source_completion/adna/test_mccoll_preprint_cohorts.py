"""Reproduce aggregate differences without publishing source workbook records."""

from collections import Counter
import csv
import hashlib
import importlib
from io import BytesIO
import json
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


def test_journal_and_preprint_metadata_when_selected() -> None:
    names = (
        "BIJUX_MCCOLL_GERMANIC_V2",
        "BIJUX_MCCOLL_GERMANIC_FINAL",
        "BIJUX_MCCOLL_CELTIC_V3",
        "BIJUX_MCCOLL_CELTIC_FINAL",
    )
    selected = [os.environ.get(name) for name in names]
    if selected[1] is None and selected[3] is None:
        pytest.skip("Journal metadata workbooks not selected")
    if any(value is None for value in selected):
        raise ValueError("Select all four journal and preprint workbooks")
    try:
        openpyxl = importlib.import_module("openpyxl")
    except ImportError:
        pytest.fail("Selected workbook replay requires openpyxl 3.1.5")
    specs = (
        (
            "S5.1. Clustered Ancient Samples",
            "b94c214e2b018c0446d718bab910505df3b4fb7ce4cd128c7f021edea2e75bf3",
        ),
        (
            "S5.1. Clustered Ancient Samples",
            "bdf377f064e7775a01b6fbd52a2a0ae893291b3e9f8e7a1514d8cbac8b24937f",
        ),
        (
            "S1.1. Sample metadata",
            "ea882decc159f2d6d268548f2b1f94a3b08411b145293c7c20e73b302965140b",
        ),
        (
            "S1.1 Sample metadata",
            "f72f602f15e9f74e95211314907318d1d0c48bbf5a39c472a26e2a06ee8d284d",
        ),
    )
    tables = []
    for name, (sheet, expected) in zip(selected, specs, strict=True):
        assert name is not None
        raw = Path(name).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == expected
        workbook = openpyxl.load_workbook(BytesIO(raw), read_only=True, data_only=True)
        try:
            tables.append(_rows(workbook[sheet]))
        finally:
            workbook.close()

    for (
        index,
        expected_fields,
        expected_changed_ids,
        expected_differences,
        expected_types,
    ) in (
        (
            0,
            (set[str](), set[str]()),
            574,
            {"hgYMajor": 62, "ISOGG_minimum": 505, "hgYMinor": 568},
            {"hgYMajor": 4, "ISOGG_minimum": 229, "hgYMinor": 229},
        ),
        (
            2,
            (set[str](), {"archaeological assignment"}),
            26,
            {
                "age14C": 7,
                "ageAverage": 17,
                "ageHigh": 23,
                "ageLow": 23,
                "ageRaw": 17,
                "datingSource": 26,
            },
            {"ageHigh": 23, "ageLow": 23},
        ),
    ):
        left_fields, left = tables[index]
        right_fields, right = tables[index + 1]
        assert len(left) == len(right) == 4587
        assert left.keys() == right.keys()
        assert (
            left_fields - right_fields,
            right_fields - left_fields,
        ) == expected_fields
        changed: Counter[str] = Counter()
        changed_types: Counter[str] = Counter()
        changed_ids = set()
        for identity in left:
            for field in left_fields & right_fields:
                a, b = left[identity][field], right[identity][field]
                if type(a) is not type(b):
                    changed_types[field] += 1
                if type(a) is not type(b) or a != b:
                    changed[field] += 1
                    changed_ids.add(identity)
        assert len(changed_ids) == expected_changed_ids
        assert dict(changed) == expected_differences
        assert dict(changed_types) == expected_types
    for name, (_, expected) in zip(selected, specs, strict=True):
        assert name is not None
        assert hashlib.sha256(Path(name).read_bytes()).hexdigest() == expected


def test_journal_known_specimen_metadata_when_selected() -> None:
    preprint = os.environ.get("BIJUX_MCCOLL_GERMANIC_V2")
    final = os.environ.get("BIJUX_MCCOLL_GERMANIC_FINAL")
    if final is None:
        pytest.skip("Germanic journal metadata workbook not selected")
    if preprint is None:
        raise ValueError("Select the Germanic preprint workbook as well")
    openpyxl = importlib.import_module("openpyxl")
    root = Path(__file__).resolve().parents[5]
    context = json.loads(
        (
            root
            / "reports/science/aadr-nordic-entities/country-support/mccoll-source-context.json"
        ).read_bytes()
    )
    targets = {
        item["owner_literal"]
        for item in context["worksheet_context"]
        if item["sheet_name"] == "S1.1. New Ancient Samples metad"
    }
    assert len(targets) == 5
    assert {item["genetic_id"] for item in context["aadr_context"]} == {
        "CGG_2_105915.SG",
        "CGG_2_105916.SG",
    }
    aadr_ids = {item["genetic_id"] for item in context["aadr_context"]}
    source_report = json.loads(
        (
            root / "reports/science/aadr-nordic-entities/country-support/report.json"
        ).read_bytes()
    )
    assert source_report["source_release"] == "v66"
    panel_sources = [
        item
        for item in source_report["source_inputs"]
        if item["path"].endswith(".anno")
    ]
    assert {item["sha256"] for item in panel_sources} == {
        "a2b204a4d1bedb9d2e2930c1402f8414c1176afb2a1634ad3d6c7b38aaf288b3",
        "3f571288de0578478d91126d46c30e80bd06193769ffa3e7cf50bd2885e8fdbe",
    }
    for source in panel_sources:
        raw = (root / source["path"]).read_bytes()
        assert len(raw) == source["bytes"]
        assert hashlib.sha256(raw).hexdigest() == source["sha256"]
        rows = csv.reader(raw.decode("utf-8").splitlines(), delimiter="\t")
        next(rows)
        found = Counter(row[0] for row in rows if row and row[0] in aadr_ids)
        assert found == Counter({identity: 1 for identity in aadr_ids})
    specs = (
        (
            Path(preprint),
            "b94c214e2b018c0446d718bab910505df3b4fb7ce4cd128c7f021edea2e75bf3",
        ),
        (
            Path(final),
            "bdf377f064e7775a01b6fbd52a2a0ae893291b3e9f8e7a1514d8cbac8b24937f",
        ),
    )
    tables = []
    for path, expected in specs:
        raw = path.read_bytes()
        assert hashlib.sha256(raw).hexdigest() == expected
        workbook = openpyxl.load_workbook(BytesIO(raw), read_only=True, data_only=True)
        try:
            values = iter(workbook["S1.1. New Ancient Samples metad"].values)
            header = next(values)
            counts = Counter(
                value for value in header if isinstance(value, str) and value
            )
            unique = {name for name, count in counts.items() if count == 1}
            duplicates = {name: count for name, count in counts.items() if count > 1}
            selected: dict[str, dict[str, object]] = {}
            for row in values:
                record = {
                    name: value
                    for name, value in zip(header, row, strict=True)
                    if name in unique
                }
                identity = record["GeoGenetics_ID"]
                if identity in targets:
                    if identity in selected:
                        raise ValueError("Duplicate source-owned specimen label")
                    selected[identity] = record
            tables.append((unique, duplicates, selected))
        finally:
            workbook.close()
    (left_fields, left_duplicates, left), (right_fields, right_duplicates, right) = (
        tables
    )
    assert left_duplicates == {}
    assert right_duplicates == {"flag": 2}
    assert left.keys() == right.keys() == targets
    assert len(left_fields & right_fields) == 46
    changed: Counter[str] = Counter()
    changed_types: Counter[str] = Counter()
    for identity in targets:
        for field in left_fields & right_fields:
            a, b = left[identity][field], right[identity][field]
            if type(a) is not type(b):
                changed_types[field] += 1
            if type(a) is not type(b) or a != b:
                changed[field] += 1
    assert dict(changed) == {"hgYMajor": 5, "hgYMinor": 5}
    assert dict(changed_types) == {"hgYMajor": 3, "hgYMinor": 3}
    for path, expected in specs:
        assert hashlib.sha256(path.read_bytes()).hexdigest() == expected
