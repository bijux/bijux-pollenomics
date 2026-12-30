"""Worksheet coordinates retain the source locations used by sample records."""

from io import BytesIO
from zipfile import BadZipFile, ZipFile

import pytest

from bijux_pollenomics.adna.projects.sample_master.tables.workbook import (
    _read_xlsx_member_payload_rows,
    _read_xlsx_payload_rows,
)


def workbook(
    rows: str, *, target: str = "worksheets/sheet.xml", shared: str = ""
) -> bytes:
    output = BytesIO()
    with ZipFile(output, "w") as archive:
        archive.writestr(
            "xl/workbook.xml",
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Data" r:id="r1"/></sheets></workbook>',
        )
        shared_rel = (
            '<Relationship Id="r2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings" Target="sharedStrings.xml"/>'
            if shared
            else ""
        )
        archive.writestr(
            "xl/_rels/workbook.xml.rels",
            f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="r1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="{target}"/>{shared_rel}</Relationships>',
        )
        archive.writestr(
            "xl/worksheets/sheet.xml",
            f'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>{rows}</sheetData></worksheet>',
        )
        if shared:
            archive.writestr(
                "xl/sharedStrings.xml",
                f'<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">{shared}</sst>',
            )
    return output.getvalue()


def test_sparse_rows_columns_and_rich_strings_keep_source_addresses() -> None:
    payload = workbook(
        '<row r="1"><c r="A1" t="s"><v>0</v></c><c r="C1" t="inlineStr"><is><r><t>open</t></r><r><t> land</t></r></is></c></row><row r="3"><c r="B3"><v>7</v></c></row>',
        target="/xl/worksheets/sheet.xml",
        shared="<si><t>first</t></si>",
    )
    assert _read_xlsx_payload_rows(payload, sheet_name="Data") == (
        ("first", "", "open land"),
        (),
        ("", "7"),
    )


@pytest.mark.parametrize(
    "rows",
    [
        '<row r="1"><c r="A1"/><c r="A1"/></row>',
        '<row r="1"><c r="A2"/></row>',
        '<row r="1"><c r="XFE1"/></row>',
        '<row r="1"><c r="A12345678"/></row>',
        '<row r="1"><c r="1"/></row>',
        '<row r="1"/><row r="1"/>',
        '<row r="1"><c r="A1" t="s"><v>-1</v></c></row>',
        '<row r="1"><c r="A1" t="s"><v>1</v></c></row>',
    ],
)
def test_malformed_addresses_and_shared_indices_are_refused(rows: str) -> None:
    with pytest.raises(ValueError):
        _read_xlsx_payload_rows(
            workbook(rows, shared="<si><t>only</t></si>"), sheet_name="Data"
        )


def test_optional_member_absence_is_not_corrupt_selected_workbook() -> None:
    outer = BytesIO()
    with ZipFile(outer, "w") as archive:
        archive.writestr("broken.xlsx", b"not a workbook")
        archive.writestr("empty.xlsx", workbook(""))
    assert (
        _read_xlsx_member_payload_rows(
            outer.getvalue(), member_name="missing.xlsx", sheet_name="Data"
        )
        == ()
    )
    with pytest.raises(ValueError, match="Required workbook member is missing"):
        _read_xlsx_member_payload_rows(
            outer.getvalue(),
            member_name="missing.xlsx",
            sheet_name="Data",
            required_member=True,
        )
    assert (
        _read_xlsx_member_payload_rows(
            outer.getvalue(),
            member_name="empty.xlsx",
            sheet_name="Data",
            required_member=True,
        )
        == ()
    )
    with pytest.raises(BadZipFile):
        _read_xlsx_member_payload_rows(
            outer.getvalue(), member_name="broken.xlsx", sheet_name="Data"
        )


def test_selected_nonworksheet_xml_is_refused() -> None:
    payload = workbook('<row r="1"/>')
    source = BytesIO(payload)
    changed = BytesIO()
    with ZipFile(source) as original, ZipFile(changed, "w") as rebuilt:
        for entry in original.infolist():
            content = original.read(entry)
            if entry.filename == "xl/worksheets/sheet.xml":
                content = b'<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"/>'
            rebuilt.writestr(entry.filename, content)
    with pytest.raises(ValueError, match="not a worksheet"):
        _read_xlsx_payload_rows(changed.getvalue(), sheet_name="Data")


def test_phonetic_guides_do_not_change_visible_rich_text() -> None:
    rows = '<row r="1"><c r="A1" t="inlineStr"><is><r><t>actual</t></r><rPh><t>guide</t></rPh></is></c><c r="B1" t="s"><v>0</v></c></row>'
    shared = "<si><r><t>source</t></r><rPh><t>guide</t></rPh></si>"
    assert _read_xlsx_payload_rows(
        workbook(rows, shared=shared), sheet_name="Data"
    ) == (("actual", "source"),)


def test_worksheet_with_dtd_is_refused() -> None:
    from defusedxml.common import DTDForbidden

    payload = workbook('<row r="1"/>')
    changed = BytesIO()
    with ZipFile(BytesIO(payload)) as original, ZipFile(changed, "w") as rebuilt:
        for entry in original.infolist():
            content = original.read(entry)
            if entry.filename == "xl/worksheets/sheet.xml":
                content = b"<!DOCTYPE worksheet>" + content
            rebuilt.writestr(entry.filename, content)
    with pytest.raises(DTDForbidden):
        _read_xlsx_payload_rows(changed.getvalue(), sheet_name="Data")


def test_relationship_cannot_escape_package() -> None:
    with pytest.raises(ValueError, match="invalid workbook relationship"):
        _read_xlsx_payload_rows(
            workbook('<row r="1"/>', target="../../outside.xml"), sheet_name="Data"
        )


def test_bounded_decoded_slots_and_archive_work(monkeypatch) -> None:
    from bijux_pollenomics.adna.projects.sample_master.tables import workbook as reader

    payload = workbook('<row r="1"><c r="B1"><v>1</v></c></row>')
    monkeypatch.setattr(reader, "_MAX_CELLS", 1)
    with pytest.raises(ValueError, match="cell limit"):
        reader._decode_xlsx_rows(payload, "Data")
    monkeypatch.setattr(reader, "_MAX_ARCHIVE_MEMBERS", 1)
    with pytest.raises(ValueError, match="member limit"):
        reader._decode_xlsx_rows(payload, "Data")


@pytest.mark.parametrize(
    "cell",
    [
        '<c r="A1" t="inlineStr"><v>evidence</v></c>',
        '<c r="A1"><v>one</v><v>two</v></c>',
        '<c r="A1" t="inlineStr"><is><t>one</t></is><is><t>two</t></is></c>',
        '<c r="A1" t="s"><v>٠</v></c>',
        '<c r="A1"><is><t>unexpected</t></is></c>',
    ],
)
def test_contradictory_cell_encodings_are_refused(cell: str) -> None:
    with pytest.raises(ValueError):
        _read_xlsx_payload_rows(
            workbook(f'<row r="1">{cell}</row>', shared="<si><t>one</t></si>"),
            sheet_name="Data",
        )


def test_shared_string_relationship_selects_declared_part() -> None:
    payload = workbook(
        '<row r="1"><c r="A1" t="s"><v>0</v></c></row>', shared="<si><t>decoy</t></si>"
    )
    changed = BytesIO()
    with ZipFile(BytesIO(payload)) as original, ZipFile(changed, "w") as rebuilt:
        for entry in original.infolist():
            content = original.read(entry)
            if entry.filename == "xl/_rels/workbook.xml.rels":
                content = content.replace(
                    b'Target="sharedStrings.xml"', b'Target="strings/source.xml"'
                )
            rebuilt.writestr(entry.filename, content)
        rebuilt.writestr(
            "xl/strings/source.xml",
            '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><si><t>authority</t></si></sst>',
        )
    assert _read_xlsx_payload_rows(changed.getvalue(), sheet_name="Data") == (
        ("authority",),
    )


def test_selected_worksheet_relationship_requires_worksheet_type() -> None:
    payload = workbook('<row r="1"><c r="A1"><v>123</v></c></row>')
    changed = BytesIO()
    with ZipFile(BytesIO(payload)) as original, ZipFile(changed, "w") as rebuilt:
        for entry in original.infolist():
            content = original.read(entry)
            if entry.filename == "xl/_rels/workbook.xml.rels":
                content = content.replace(
                    b"/relationships/worksheet", b"/relationships/styles"
                )
            rebuilt.writestr(entry.filename, content)
    with pytest.raises(ValueError, match="worksheet relationship type"):
        _read_xlsx_payload_rows(changed.getvalue(), sheet_name="Data")


def test_hidden_selected_sheet_ignores_unrelated_chartsheet() -> None:
    payload = workbook('<row r="1"><c r="A1"><v>7</v></c></row>')
    changed = BytesIO()
    with ZipFile(BytesIO(payload)) as original, ZipFile(changed, "w") as rebuilt:
        for entry in original.infolist():
            content = original.read(entry)
            if entry.filename == "xl/workbook.xml":
                content = content.replace(
                    b'<sheet name="Data" r:id="r1"/>',
                    b'<sheet name="Plot" r:id="r3"/><sheet name="Data" state="veryHidden" r:id="r1"/>',
                )
            if entry.filename == "xl/_rels/workbook.xml.rels":
                content = content.replace(
                    b"</Relationships>",
                    b'<Relationship Id="r3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/chartsheet" Target="chartsheets/plot.xml"/></Relationships>',
                )
            rebuilt.writestr(entry.filename, content)
    assert _read_xlsx_payload_rows(changed.getvalue(), sheet_name="Data") == (("7",),)


def test_omitted_addresses_follow_xml_cell_order_with_row_anchors() -> None:
    rows = '<row><c r="C1"><v>third</v></c><c><v>fourth</v></c><c r="A1"><v>first</v></c><c><v>second</v></c></row><row r="3"><c r="B3"><v>later</v></c></row><row><c r="A5"><v>anchored</v></c><c><v>next</v></c></row>'
    assert _read_xlsx_payload_rows(workbook(rows), sheet_name="Data") == (
        ("first", "second", "third", "fourth"),
        (),
        ("", "later"),
        (),
        ("anchored", "next"),
    )


@pytest.mark.parametrize(
    "rows",
    [
        "<row><c/><c/></row>",
        '<row><c r="A1"/><c r="B2"/></row>',
        '<row><c/><c r="A1"/></row>',
        '<row r="1"><c r="A2"/></row>',
        '<row r="1"><c r="XFD1"/><c/></row>',
        '<row r="2"/><row r="2"/>',
    ],
)
def test_omitted_addresses_refuse_missing_anchors_collisions_or_overflow(
    rows: str,
) -> None:
    with pytest.raises(ValueError):
        _read_xlsx_payload_rows(workbook(rows), sheet_name="Data")


def test_implicit_cells_on_explicit_row_use_consecutive_columns() -> None:
    rows = '<row r="1"><c><v>alpha</v></c><c><v>beta</v></c></row>'
    assert _read_xlsx_payload_rows(workbook(rows), sheet_name="Data") == (
        ("alpha", "beta"),
    )
