"""Worksheet relationships and physical cells retain one identity."""

from collections.abc import Callable
from io import BytesIO
from pathlib import Path
import re
import runpy
from zipfile import ZipFile

import pytest

from bijux_pollenomics.collection.intake import bounded_workbooks as workbooks
from bijux_pollenomics.collection.intake.bounded_workbooks import (
    CapturedWorkbook,
    read_xlsx_sheet_rows,
    read_xlsx_sheet_rows_bytes,
)
from bijux_pollenomics.collection.sources.landclim.grid import (
    landclim_ii_quality_lookup,
)
from bijux_pollenomics.collection.sources.quarantine import IntakeRefusal
from bijux_pollenomics.collection.sources.rootsi.ooxml import read_first_worksheet

write_xlsx = runpy.run_path(
    str(Path(__file__).resolve().parents[3] / "support/workbooks.py")
)["write_xlsx"]


def _replace_member(
    payload: bytes, member: str, transform: Callable[[bytes], bytes]
) -> bytes:
    output = BytesIO()
    with ZipFile(BytesIO(payload)) as source, ZipFile(output, "w") as target:
        for info in source.infolist():
            data = source.read(info.filename)
            if info.filename == member:
                data = transform(data)
            target.writestr(info, data)
    return output.getvalue()


def test_absolute_and_relative_worksheet_targets_match_across_entry_points(
    tmp_path: Path,
) -> None:
    path = tmp_path / "source.xlsx"
    write_xlsx(path, {"Data": [["label"], ["", 42]]})
    relative = path.read_bytes()
    absolute = _replace_member(
        relative,
        "xl/_rels/workbook.xml.rels",
        lambda data: data.replace(b'Target="worksheets/', b'Target="/xl/worksheets/'),
    )
    assert absolute != relative
    expected = [["label"], ["", "42"]]
    assert read_xlsx_sheet_rows(path, "Data") == expected
    assert read_xlsx_sheet_rows_bytes(absolute, "Data") == expected
    assert (
        read_xlsx_sheet_rows(CapturedWorkbook("captured.xlsx", absolute), "Data")
        == expected
    )
    path.write_bytes(absolute)
    assert read_xlsx_sheet_rows(path, "Data") == expected


@pytest.mark.parametrize("reverse", [False, True])
def test_landclim_quality_refuses_duplicate_cell_in_either_order(
    tmp_path: Path, reverse: bool
) -> None:
    path = tmp_path / "quality.xlsx"
    from bijux_pollenomics.collection.sources.landclim.time_windows import (
        time_window_from_tw_filename,
    )

    windows = [
        time_window_from_tw_filename(f"TW{i}.csv").removesuffix(" BP")
        for i in range(1, 26)
    ]
    write_xlsx(
        path,
        {
            "GC_quality_by_TW": [
                ["LCGRID_ID", "lonDD", "latDD", *windows],
                ["GC001", "17.5", "59.5", *([1] * 25)],
            ]
        },
    )
    assert landclim_ii_quality_lookup(path)["GC001"]["0-100 BP"] == "high"

    def duplicate(data: bytes) -> bytes:
        match = re.search(rb'<c r="D2"[^>]*>.*?</c>', data)
        assert match is not None
        high = match.group()
        low = b'<c r="D2"><v>2</v></c>'
        return data.replace(high, low + high if reverse else high + low, 1)

    altered = _replace_member(path.read_bytes(), "xl/worksheets/sheet1.xml", duplicate)
    path.write_bytes(altered)
    with pytest.raises(ValueError, match="Repeated worksheet cell address"):
        landclim_ii_quality_lookup(path)
    with pytest.raises(ValueError, match="Repeated worksheet cell address"):
        read_xlsx_sheet_rows_bytes(altered, "GC_quality_by_TW")


@pytest.mark.parametrize("reverse", [False, True])
def test_landclim_quality_refuses_cell_address_from_another_row(
    tmp_path: Path, reverse: bool
) -> None:
    path = tmp_path / "quality.xlsx"
    from bijux_pollenomics.collection.sources.landclim.time_windows import (
        time_window_from_tw_filename,
    )

    windows = [
        time_window_from_tw_filename(f"TW{i}.csv").removesuffix(" BP")
        for i in range(1, 26)
    ]
    write_xlsx(
        path,
        {
            "GC_quality_by_TW": [
                ["LCGRID_ID", "lonDD", "latDD", *windows],
                ["GC001", "17.5", "59.5", *([1] * 25)],
            ]
        },
    )

    def conflict(data: bytes) -> bytes:
        match = re.search(rb'<c r="D2"[^>]*>.*?</c>', data)
        assert match is not None
        high = match.group()
        wrong_row = b'<c r="D3"><v>2</v></c>'
        return data.replace(high, wrong_row + high if reverse else high + wrong_row, 1)

    path.write_bytes(
        _replace_member(path.read_bytes(), "xl/worksheets/sheet1.xml", conflict)
    )
    with pytest.raises(ValueError, match="cell address conflicts with row"):
        landclim_ii_quality_lookup(path)


@pytest.mark.parametrize("reference", ["", "?", "A0"])
def test_worksheet_refuses_missing_or_malformed_cell_addresses(
    tmp_path: Path, reference: str
) -> None:
    path = tmp_path / "source.xlsx"
    write_xlsx(path, {"Data": [[42]]})
    altered = _replace_member(
        path.read_bytes(),
        "xl/worksheets/sheet1.xml",
        lambda data: data.replace(b'r="A1"', f'r="{reference}"'.encode(), 1),
    )
    with pytest.raises(ValueError, match="Invalid worksheet cell address"):
        read_xlsx_sheet_rows_bytes(altered, "Data")


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("owner", ["sheet", "relationship", "row"])
def test_workbook_refuses_conflicting_owners_in_both_orders(
    tmp_path: Path, owner: str, reverse: bool
) -> None:
    path = tmp_path / "source.xlsx"
    write_xlsx(path, {"Data": [["label", "first"]], "Other": [["second"]]})
    cases = {
        "sheet": ("xl/workbook.xml", "repeated workbook sheet name"),
        "relationship": (
            "xl/_rels/workbook.xml.rels",
            "repeated workbook relationship ID",
        ),
        "row": ("xl/worksheets/sheet1.xml", "Repeated physical worksheet row"),
    }
    member, expected = cases[owner]

    def change(xml: bytes) -> bytes:
        if owner == "row":
            match = re.search(rb'<row r="1">.*?</row>', xml)
            assert match is not None
            row = match.group()
            other = b'<row r="1"><c r="C1"><v>2</v></c></row>'
            return xml.replace(row, other + row if reverse else row + other)
        if owner == "sheet":
            xml = xml.replace(b'name="Other"', b'name="Data"')
        else:
            xml = xml.replace(b'Id="rId2"', b'Id="rId1"')
        if reverse:
            expression = (
                rb"<sheet [^>]+/>" if owner == "sheet" else rb"<Relationship [^>]+/>"
            )
            first, second = list(re.finditer(expression, xml))[:2]
            return (
                xml[: first.start()]
                + second.group()
                + xml[first.end() : second.start()]
                + first.group()
                + xml[second.end() :]
            )
        return xml

    payload = _replace_member(path.read_bytes(), member, change)
    with pytest.raises(ValueError, match=expected):
        read_xlsx_sheet_rows_bytes(payload, "Data")


@pytest.mark.parametrize("index", ["-1", "1"])
def test_shared_labels_require_an_index_in_the_declared_table(
    tmp_path: Path,
    index: str,
) -> None:
    path = tmp_path / "source.xlsx"
    write_xlsx(path, {"Data": [["source label"]]})
    payload = _replace_member(
        path.read_bytes(),
        "xl/worksheets/sheet1.xml",
        lambda xml: re.sub(
            rb'<c r="A1"[^>]*>.*?</c>',
            f'<c r="A1" t="s"><v>{index}</v></c>'.encode(),
            xml,
            count=1,
        ),
    )
    payload = _replace_member(
        payload,
        "xl/sharedStrings.xml",
        lambda _: (
            b'<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><si><t>Only label</t></si></sst>'
        ),
    )
    with pytest.raises(ValueError, match="shared-string index"):
        read_xlsx_sheet_rows_bytes(payload, "Data")
    with pytest.raises(IntakeRefusal, match="invalid_shared_string_reference"):
        read_first_worksheet(BytesIO(payload))


def test_sparse_inline_runs_exclude_phonetic_guides(tmp_path: Path) -> None:
    path = tmp_path / "source.xlsx"
    write_xlsx(path, {"Data": [[42]]})
    altered = _replace_member(
        path.read_bytes(),
        "xl/worksheets/sheet1.xml",
        lambda xml: re.sub(
            rb'<c r="A1"[^>]*>.*?</c>',
            b'<c r="C1" t="inlineStr"><is><r><t>First</t></r><rPh sb="0" eb="1"><t>guide</t></rPh><r><t> label</t></r></is></c>',
            xml,
            count=1,
        ),
    )
    assert read_xlsx_sheet_rows_bytes(altered, "Data") == [["", "", "First label"]]


def test_workbook_checks_declared_limits_before_resolving_source_rows(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "source.xlsx"
    write_xlsx(path, {"Data": [[42]]})
    with ZipFile(path) as archive:
        actual_size = sum(part.file_size for part in archive.infolist())
    monkeypatch.setattr(workbooks, "_MAX_EXPANDED_BYTES", actual_size)
    assert read_xlsx_sheet_rows(path, "Data") == [["42"]]
    monkeypatch.setattr(workbooks, "_MAX_EXPANDED_BYTES", actual_size - 1)
    with pytest.raises(ValueError, match="expanded size limit"):
        read_xlsx_sheet_rows(path, "Data")


def test_supported_worksheet_grid_limits() -> None:
    assert workbooks.column_index_from_reference("XFD1048576") == 16_383
    with pytest.raises(ValueError, match="column exceeds"):
        workbooks.column_index_from_reference("XFE1")
    with pytest.raises(ValueError, match="cell address"):
        workbooks.column_index_from_reference("A1048577")
