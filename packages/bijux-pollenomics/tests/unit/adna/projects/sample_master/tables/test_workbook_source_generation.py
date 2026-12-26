"""Workbook readers bind decoded rows to observed source bytes."""

from __future__ import annotations

from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile

from bijux_pollenomics.adna.projects.sample_master.tables import workbook


def _workbook(first: str, second: str) -> bytes:
    output = BytesIO()
    with ZipFile(output, "w", compression=ZIP_STORED) as archive:
        archive.writestr(
            "xl/workbook.xml",
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="First" r:id="r1"/><sheet name="Second" r:id="r2"/></sheets></workbook>',
        )
        archive.writestr(
            "xl/_rels/workbook.xml.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="r1" Target="worksheets/s1.xml"/><Relationship Id="r2" Target="worksheets/s2.xml"/></Relationships>',
        )
        for name, value in (("s1.xml", first), ("s2.xml", second)):
            archive.writestr(
                f"xl/worksheets/{name}",
                f'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row><c><v>{value}</v></c></row></sheetData></worksheet>',
            )
    return output.getvalue()


def test_bundle_member_and_sheet_are_distinct_cache_inputs(tmp_path: Path) -> None:
    path = tmp_path / "bundle.zip"
    with ZipFile(path, "w", compression=ZIP_STORED) as archive:
        archive.writestr("one.xlsx", _workbook("1", "2"))
        archive.writestr("two.xlsx", _workbook("3", "4"))
    read = workbook._read_xlsx_member_rows
    workbook.clear_workbook_caches()
    assert read(path, member_name="one.xlsx", sheet_name="First") == (("1",),)
    assert read(path, member_name="one.xlsx", sheet_name="Second") == (("2",),)
    assert read(path, member_name="two.xlsx", sheet_name="First") == (("3",),)
    before = workbook._cached_xlsx_rows.cache_info().hits
    assert read(path, member_name="one.xlsx", sheet_name="First") == (("1",),)
    assert workbook._cached_xlsx_rows.cache_info().hits == before + 1


def test_published_reindeer_parses_the_verified_bytes(
    tmp_path: Path, monkeypatch
) -> None:
    from bijux_pollenomics.adna.projects.sample_master.tables.reindeer import published

    path = tmp_path / published.PUBLISHED_TABLE_PATH.removeprefix("data/")
    path.parent.mkdir(parents=True)
    original = b"verified generation"
    path.write_bytes(original)
    expected = sha256(original).hexdigest()
    path.with_suffix(".xlsx.metadata.json").write_text(
        json.dumps({"content_sha256": expected, "archive_member": path.name})
    )
    monkeypatch.setattr(published, "_TABLE_SHA256", expected)

    def capture_then_replace(source: Path) -> bytes:
        data = source.read_bytes()
        source.write_bytes(b"replacement generation")
        return data

    def parse(data: bytes, *, sheet_name: str):
        assert data == original
        assert sheet_name == "Tabellenblatt1"
        rows = []
        for name in sorted(published._EXPECTED_ANCIENT):
            cells = [""] * 15
            cells[0], cells[7], cells[14] = name, "ancient", "PRJEB60484"
            rows.append(tuple(cells))
        for number in range(90):
            cells = [""] * 15
            cells[0], cells[7] = f"modern-{number}", "modern"
            rows.append(tuple(cells))
        return ((), (), *rows)

    monkeypatch.setattr(published, "read_source_artifact_bytes", capture_then_replace)
    monkeypatch.setattr(published, "_read_xlsx_payload_rows", parse)
    assert (
        set(published.read_published_reindeer_table(tmp_path))
        == published._EXPECTED_ANCIENT
    )
    assert path.read_bytes() == b"replacement generation"
