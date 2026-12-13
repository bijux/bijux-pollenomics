"""Worksheet relationships and physical cells retain one identity."""

from collections.abc import Callable
from io import BytesIO
from pathlib import Path
import re
import runpy
from zipfile import ZipFile

import pytest

from bijux_pollenomics.collection.intake.workbooks import (
    CapturedWorkbook,
    read_xlsx_sheet_rows,
    read_xlsx_sheet_rows_bytes,
)
from bijux_pollenomics.collection.sources.landclim.grid import (
    landclim_ii_quality_lookup,
)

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
