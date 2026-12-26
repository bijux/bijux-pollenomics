"""Native addresses and missing identifiers survive publication intake."""

from __future__ import annotations

from io import BytesIO
from zipfile import ZipFile

import pytest

from bijux_pollenomics.collection.sources.landclim.publication_rows import (
    publication_records,
)


def workbook(rows: str) -> bytes:
    """Build inert workbook bytes with nonconsecutive source row addresses."""
    output = BytesIO()
    namespace = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    with ZipFile(output, "w") as archive:
        archive.writestr(
            "xl/workbook.xml",
            f'<workbook xmlns="{namespace}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Metadata" sheetId="1" r:id="rId1"/></sheets></workbook>',
        )
        archive.writestr(
            "xl/_rels/workbook.xml.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Target="worksheets/sheet1.xml" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet"/></Relationships>',
        )
        archive.writestr(
            "xl/styles.xml",
            f'<styleSheet xmlns="{namespace}"><numFmts count="1"><numFmt numFmtId="164" formatCode="0.0000"/></numFmts><cellXfs count="2"><xf numFmtId="0"/><xf numFmtId="164"/></cellXfs></styleSheet>',
        )
        archive.writestr(
            "xl/worksheets/sheet1.xml",
            f'<worksheet xmlns="{namespace}"><sheetData>{rows}</sheetData></worksheet>',
        )
    return output.getvalue()


def test_missing_sequence_is_retained_at_original_address() -> None:
    """A missing identifier cannot remove a nonempty record from the denominator."""
    payload = workbook(
        '<row r="1"><c r="A1" t="inlineStr"><is><t>header</t></is></c></row><row r="9"><c r="A9" t="inlineStr"><is><t>Known site without sequence</t></is></c><c r="E9" s="1"><v>14.123456789</v></c></row><row r="12"><c r="A12"/></row>'
    )
    records = publication_records(payload, "937075", "source.xlsx", "Metadata", 1)
    assert len(records) == 1
    assert records[0].worksheet_row == 9
    assert records[0].source_id == "937075:source.xlsx#Metadata!9"
    assert "B" not in dict(records[0].cells)
    assert dict(records[0].formats)["E"] == "0.0000"
    assert dict(records[0].cells)["E"] == "14.123456789"
    assert records[0].header_cells == ((1, (("A", "header"),)),)


@pytest.mark.parametrize(
    "rows",
    [
        '<row r="3"><c r="A4"><v>1</v></c></row>',
        '<row r="3"><c r="A3"><v>1</v></c><c r="A3"><v>2</v></c></row>',
        '<row r="3"><c r="A3"><f>1+1</f><v>2</v></c></row>',
        '<row r="3"><c r="A3" s="99"><v>1</v></c></row>',
        '<row r="3"><c r="A3"><v>1</v></c></row><row r="3"><c r="A3"><v>2</v></c></row>',
    ],
)
def test_source_address_formula_and_format_corruption_refused(rows: str) -> None:
    """Corrupt source cells cannot become differently owned publication rows."""
    with pytest.raises(ValueError):
        publication_records(workbook(rows), "937075", "source.xlsx", "Metadata", 1)
