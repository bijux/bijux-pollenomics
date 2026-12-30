"""LandClim lineage parsing preserves row identity without DTD semantics."""

from __future__ import annotations

from pathlib import Path
from zipfile import ZipFile

import pytest

from bijux_pollenomics.collection.intake import workbooks
from bijux_pollenomics.collection.sources.landclim.time_windows.landclim_i import (
    _require_native_row_numbers,
)
from tests.support.workbooks import write_xlsx


@pytest.mark.parametrize(
    "member",
    ["xl/workbook.xml", "xl/_rels/workbook.xml.rels", "xl/worksheets/sheet1.xml"],
)
@pytest.mark.parametrize(
    "declaration", [b"<!DOCTYPE x>", b'<!DOCTYPE x [<!ENTITY e "x">]>']
)
def test_lineage_rejects_dtd_in_workbook_members(
    tmp_path: Path, member: str, declaration: bytes
) -> None:
    original = tmp_path / "original.xlsx"
    target = tmp_path / "unsafe.xlsx"
    write_xlsx(original, {"Sheet1": [["A"]]})
    with ZipFile(original) as src, ZipFile(target, "w") as dst:
        for item in src.infolist():
            data = src.read(item.filename)
            if item.filename == member:
                data = declaration + data
            dst.writestr(item.filename, data)
    with pytest.raises(ValueError):
        _require_native_row_numbers(target, "Sheet1")


def test_lineage_accepts_valid_native_row(tmp_path: Path) -> None:
    target = tmp_path / "valid.xlsx"
    write_xlsx(target, {"Sheet1": [["A"]]})
    _require_native_row_numbers(target, "Sheet1")


def test_lineage_refuses_xml_over_bounded_size(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "bounded.xlsx"
    write_xlsx(target, {"Sheet1": [["A"]]})
    monkeypatch.setattr(workbooks, "_MAX_WORKBOOK_XML_BYTES", 5)
    with pytest.raises(ValueError, match="exceeds reader limit"):
        _require_native_row_numbers(target, "Sheet1")


def test_shared_workbook_reader_refuses_dtd_in_shared_strings(tmp_path: Path) -> None:
    original = tmp_path / "original.xlsx"
    target = tmp_path / "unsafe.xlsx"
    write_xlsx(original, {"Sheet1": [["A"]]})
    with ZipFile(original) as src, ZipFile(target, "w") as dst:
        for item in src.infolist():
            if item.filename != "xl/sharedStrings.xml":
                dst.writestr(item.filename, src.read(item.filename))
        dst.writestr("xl/sharedStrings.xml", b"<!DOCTYPE sst><sst/>")
    with pytest.raises(ValueError):
        workbooks.read_xlsx_sheet_rows(target, "Sheet1")


def _merge_source(path: Path) -> None:
    from bijux_pollenomics.collection.sources.landclim.time_windows.landclim_i import (
        _merge_landclim_i_time_windows,
    )

    _merge_landclim_i_time_windows(
        {}, path, value_group="test", bbox=(-180, -90, 180, 90), country_boundaries={}
    )


def test_landclim_entrypoint_refuses_malformed_container(tmp_path: Path) -> None:
    path = tmp_path / "bad.xlsx"
    path.write_bytes(b"not a zip")
    with pytest.raises(ValueError, match="ZIP is malformed"):
        _merge_source(path)


def test_landclim_entrypoint_refuses_duplicate_archive_member(tmp_path: Path) -> None:
    path = tmp_path / "duplicate.xlsx"
    write_xlsx(path, {"0-100 meanLC": [["A"]]})
    with (
        ZipFile(path, "a") as archive,
        pytest.warns(UserWarning, match="Duplicate name"),
    ):
        archive.writestr("xl/workbook.xml", "<workbook/>")
    with pytest.raises(ValueError, match="duplicate ZIP members"):
        _merge_source(path)


def test_landclim_entrypoint_refuses_oversized_xml(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "oversized.xlsx"
    write_xlsx(path, {"0-100 meanLC": [["A"]]})
    monkeypatch.setattr(workbooks, "_MAX_WORKBOOK_XML_BYTES", 5)
    with pytest.raises(ValueError, match="exceeds reader limit"):
        _merge_source(path)


def _replace_worksheet_cell_address(path: Path, target: Path, reference: str) -> None:
    with ZipFile(path) as src, ZipFile(target, "w") as dst:
        for item in src.infolist():
            data = src.read(item.filename)
            if item.filename == "xl/worksheets/sheet1.xml":
                assert b'r="A1"' in data
                data = data.replace(b'r="A1"', f'r="{reference}"'.encode(), 1)
            dst.writestr(item.filename, data)


@pytest.mark.parametrize("reference", ["XFE1", "ZZZZ1", "A1048577"])
def test_shared_reader_refuses_oversized_addresses(
    tmp_path: Path, reference: str
) -> None:
    original = tmp_path / "original.xlsx"
    target = tmp_path / "oversized-address.xlsx"
    write_xlsx(original, {"Sheet1": [["A"]]})
    _replace_worksheet_cell_address(original, target, reference)
    with pytest.raises(ValueError):
        workbooks.read_xlsx_sheet_rows(target, "Sheet1")


def test_shared_reader_bounds_materialized_slots(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "slot-bound.xlsx"
    write_xlsx(target, {"Sheet1": [["A", "B"]]})
    monkeypatch.setattr(workbooks, "_MAX_WORKBOOK_DECODED_SLOTS", 1)
    with pytest.raises(ValueError, match="decoded slots exceed reader limit"):
        workbooks.read_xlsx_sheet_rows(target, "Sheet1")


def test_shared_reader_accepts_last_spreadsheet_column(tmp_path: Path) -> None:
    original = tmp_path / "original.xlsx"
    target = tmp_path / "last-column.xlsx"
    write_xlsx(original, {"Sheet1": [["A"]]})
    _replace_worksheet_cell_address(original, target, "XFD1")
    rows = workbooks.read_xlsx_sheet_rows(target, "Sheet1")
    assert len(rows) == 1 and len(rows[0]) == 16_384 and rows[0][-1] == "A"


@pytest.mark.parametrize("reader", ["shared", "lineage"])
def test_empty_rows_count_toward_supported_reader_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, reader: str
) -> None:
    target = tmp_path / "empty-rows.xlsx"
    write_xlsx(target, {"Sheet1": [[], []]})
    monkeypatch.setattr(workbooks, "_MAX_WORKBOOK_MATERIALIZED_ROWS", 1)
    with pytest.raises(ValueError, match="rows exceed reader limit"):
        if reader == "shared":
            workbooks.read_xlsx_sheet_rows(target, "Sheet1")
        else:
            _require_native_row_numbers(target, "Sheet1")
