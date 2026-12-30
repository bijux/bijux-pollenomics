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
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="r1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/s1.xml"/><Relationship Id="r2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/s2.xml"/></Relationships>',
        )
        for name, value in (("s1.xml", first), ("s2.xml", second)):
            archive.writestr(
                f"xl/worksheets/{name}",
                f'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row r="1"><c r="A1"><v>{value}</v></c></row></sheetData></worksheet>',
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
    before_bundle = workbook._cached_xlsx_member_rows.cache_info().hits
    assert read(path, member_name="one.xlsx", sheet_name="First") == (("1",),)
    assert workbook._cached_xlsx_member_rows.cache_info().hits == before_bundle + 1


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


def test_cat_consumer_keeps_one_bundle_generation(tmp_path: Path, monkeypatch) -> None:
    from types import SimpleNamespace

    from bijux_pollenomics.adna.projects.sample_master import supplements

    bundle = tmp_path / "science.adt2642_tables s1_to_s8.zip"
    bundle.write_bytes(b"original")
    archive = tmp_path / "archive.html"
    archive.write_text("archive")
    paper = SimpleNamespace(expected_supplementary_artifacts=(str(bundle),))
    project = SimpleNamespace(project_accession="project")
    monkeypatch.setattr(supplements, "_paper_row_by_project", lambda *_: paper)
    monkeypatch.setattr(
        supplements,
        "_resolve_data_relative_path",
        lambda _root, name: bundle if str(name).endswith(".zip") else archive,
    )
    monkeypatch.setattr(supplements, "read_source_artifact_text", lambda _: "archive")
    seen = []

    def read(
        payload: bytes, *, member_name: str, sheet_name: str, required_member: bool
    ):
        assert required_member
        seen.append((payload, member_name, sheet_name))
        bundle.write_bytes(b"replaced")
        return ()

    monkeypatch.setattr(supplements, "_read_xlsx_member_payload_rows", read)
    monkeypatch.setattr(supplements, "_build_european_cat_rows", lambda **_: ())
    assert (
        supplements._european_cat_supplementary_sample_rows(tmp_path, object(), project)
        == ()
    )
    assert [item[2] for item in seen] == [
        "Table_S1",
        "Table_S3",
        "Table_S4",
        "Table_S5",
    ]
    assert {item[0] for item in seen} == {b"original"}


def test_sheep_consumer_keeps_one_bundle_generation(
    tmp_path: Path, monkeypatch
) -> None:
    from types import SimpleNamespace

    from bijux_pollenomics.adna.projects.sample_master import species_supplements

    bundle = tmp_path / "42003_2021_2794_MOESM4_ESM.zip"
    bundle.write_bytes(b"original")
    paper = SimpleNamespace(expected_supplementary_artifacts=(str(bundle),))
    project = SimpleNamespace(project_accession="project")
    monkeypatch.setattr(species_supplements, "_paper_row_by_project", lambda *_: paper)
    monkeypatch.setattr(
        species_supplements, "_resolve_data_relative_path", lambda *_: bundle
    )
    seen = []

    def read(
        payload: bytes, *, member_name: str, sheet_name: str, required_member: bool
    ):
        assert required_member
        seen.append((payload, member_name, sheet_name))
        bundle.write_bytes(b"replaced")
        return ()

    monkeypatch.setattr(species_supplements, "_read_xlsx_member_payload_rows", read)
    monkeypatch.setattr(species_supplements, "_build_sheep_table_rows", lambda **_: ())
    assert (
        species_supplements._sheep_supplementary_sample_rows(
            tmp_path, object(), project
        )
        == ()
    )
    assert [item[1] for item in seen] == [
        "Supplementary_Data_1.xlsx",
        "Supplementary_Data_2.xlsx",
    ]
    assert {item[0] for item in seen} == {b"original"}
