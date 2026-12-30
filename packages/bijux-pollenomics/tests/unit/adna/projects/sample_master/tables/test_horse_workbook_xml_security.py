"""Horse literal-cell parsing refuses DTDs in all selected workbook parts."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import pytest

from bijux_pollenomics.adna.projects.sample_master.tables.horse_source_fields.cells import (
    _horse_literal_cells,
)

from .test_horse_source_fields import _workbook


@pytest.mark.parametrize(
    "member",
    [
        "xl/workbook.xml",
        "xl/_rels/workbook.xml.rels",
        "xl/sharedStrings.xml",
        "xl/worksheets/sheet1.xml",
    ],
)
@pytest.mark.parametrize(
    "declaration", [b"<!DOCTYPE x>", b'<!DOCTYPE x [<!ENTITY e "x">]>']
)
def test_horse_rejects_dtd_in_selected_parts(
    tmp_path: Path, member: str, declaration: bytes
) -> None:
    original = _workbook(tmp_path)
    output = BytesIO()
    with ZipFile(original) as src, ZipFile(output, "w") as dst:
        for item in src.infolist():
            data = src.read(item.filename)
            if item.filename == member:
                data = declaration + data
            dst.writestr(item.filename, data)
    with pytest.raises(ValueError):
        _horse_literal_cells(output.getvalue())


def test_horse_accepts_valid_literal_cells(tmp_path: Path) -> None:
    cells, rows, _ = _horse_literal_cells(_workbook(tmp_path).read_bytes())
    assert rows == tuple(range(1, 8))
    assert cells["D5"]["formula_literal"] == "4625+67"


def test_horse_refuses_malformed_container() -> None:
    with pytest.raises(ValueError, match="ZIP is malformed"):
        _horse_literal_cells(b"not a zip")
