"""A normalization must not borrow another root's source-owned facts."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path
import shutil
from zipfile import ZipFile

from bijux_pollenomics.adna.projects.registry.samples import (
    build_species_curated_sample_rows,
)
from bijux_pollenomics.adna.workflow.normalization import (
    build_species_normalization_bundle,
)

_SOURCE = Path(
    "adna/governance/source_library/papers/10.1038-s41586-021-04018-9/supplementary"
)
_WORKBOOK = "41586_2021_4018_MOESM5_ESM.xlsx"
_WORKBOOK_SHA = "e6367f3a2b877d7940e520dd90bc3066b9530b7dac738de5b35ade9ba4a91640"
_SAMPLE = "prjeb44430:car05_hun_m2458"


def _source_dir() -> Path:
    root = next(
        p
        for p in Path(__file__).resolve().parents
        if (p / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    return root / "data" / _SOURCE


def _make_root(root: Path, *, changed: bool) -> None:
    source = _source_dir()
    assert sha256((source / _WORKBOOK).read_bytes()).hexdigest() == _WORKBOOK_SHA
    destination = root / _SOURCE
    destination.mkdir(parents=True)
    for path in source.glob("*.metadata.json"):
        shutil.copyfile(path, destination / path.name)
    workbook = destination / _WORKBOOK
    shutil.copyfile(source / _WORKBOOK, workbook)
    if not changed:
        return
    changed_workbook = destination / "controlled.xlsx"
    with ZipFile(workbook) as original, ZipFile(changed_workbook, "w") as result:
        for entry in original.infolist():
            content = original.read(entry.filename)
            if entry.filename == "xl/worksheets/sheet1.xml":
                old = b'<c r="M64" s="30"><f t="shared" si="0"/><v>4408</v></c>'
                assert content.count(old) == 1
                content = content.replace(old, old.replace(b"4408", b"4409"), 1)
            if entry.filename == "xl/sharedStrings.xml":
                old = b"46.362 N, 17.731 E"
                assert content.count(old) == 1
                content = content.replace(old, b"46.363 N, 17.731 E", 1)
            result.writestr(entry, content)
    changed_workbook.replace(workbook)


def test_normalization_follows_selected_source_across_root_switches(
    tmp_path: Path,
) -> None:
    first, second = tmp_path / "first", tmp_path / "second"
    _make_root(first, changed=False)
    _make_root(second, changed=True)
    for root, age, latitude in (
        (first, 4408, 46.362),
        (second, 4409, 46.363),
        (first, 4408, 46.362),
    ):
        curated = next(
            row
            for row in build_species_curated_sample_rows("horse", output_root=root)
            if row.stable_sample_id == _SAMPLE
        )
        assert curated.chronology_text == f"{age} BP"
        bundle = build_species_normalization_bundle("horse", output_root=root)
        sample = next(row for row in bundle.sample_records if row.master_id == _SAMPLE)
        assert sample.chronology.time_start_bp == age
        assert sample.chronology.time_end_bp == age
        assert sample.coordinates.latitude == latitude
        assert sample.project_accession == "PRJEB44430"


def test_tracked_materializer_emits_selected_root_values(tmp_path: Path) -> None:
    import json
    from unittest.mock import patch

    from bijux_pollenomics.adna.species.tracked_data import service

    root = tmp_path / "selected"
    _make_root(root, changed=True)
    with (
        patch.object(service, "_render_species_root_readme", return_value="controlled"),
        patch.object(
            service, "_render_support_summary_markdown", return_value="controlled"
        ),
        patch.object(
            service, "_species_project_recovery_deficits_payload", return_value={}
        ),
        patch.object(
            service,
            "_render_species_project_recovery_deficits_markdown",
            return_value="controlled",
        ),
    ):
        service.materialize_tracked_species_root(root, "horse")
    payload = json.loads(
        (
            root / "adna/species/equus_caballus/normalized/sample_records.json"
        ).read_text()
    )
    sample = next(row for row in payload["samples"] if row["master_id"] == _SAMPLE)
    assert sample["chronology"]["time_start_bp"] == 4409
    assert sample["chronology"]["time_end_bp"] == 4409
    assert sample["coordinates"]["latitude"] == 46.363
    assert sample["sample_lineage_locator"] == "SI Table 1!row64"


def test_public_refresh_invalidates_same_root_locality_cache(tmp_path: Path) -> None:
    import json
    from unittest.mock import patch

    from bijux_pollenomics.adna.projects.evidence.localities.evidence_rows import (
        build_project_sample_locality_evidence_rows,
    )
    from bijux_pollenomics.adna.species.tracked_data import service as tracked
    from bijux_pollenomics.reporting import service as reporting

    selected, changed = tmp_path / "selected", tmp_path / "changed"
    _make_root(selected, changed=False)
    _make_root(changed, changed=True)

    def row() -> dict[str, object]:
        return next(
            item
            for item in build_project_sample_locality_evidence_rows(
                selected, "PRJEB44430"
            )
            if item["repo_stable_sample_id"] == _SAMPLE
        )

    assert row()["chronology_text"] == "4408 BP"

    def acquire(root: Path, **_kwargs: object) -> None:
        assert root == selected
        shutil.copyfile(changed / _SOURCE / _WORKBOOK, selected / _SOURCE / _WORKBOOK)

    def materialize(root: Path, *, species_names: tuple[str, ...]) -> None:
        assert species_names == ("horse",)
        tracked.materialize_tracked_species_root(root, "horse")

    with (
        patch.object(reporting, "refresh_source_library", side_effect=acquire),
        patch.object(
            reporting, "materialize_tracked_species_adna", side_effect=materialize
        ),
        patch.object(reporting, "materialize_animal_publication_artifacts"),
        patch.object(reporting, "generate_published_reports"),
        patch.object(reporting, "_materialize_cross_species_adna_artifacts"),
        patch.object(
            reporting, "build_tracked_animal_atlas_evidence_rows", return_value=()
        ),
        patch.object(tracked, "_render_species_root_readme", return_value="controlled"),
        patch.object(
            tracked, "_render_support_summary_markdown", return_value="controlled"
        ),
        patch.object(
            tracked, "_species_project_recovery_deficits_payload", return_value={}
        ),
        patch.object(
            tracked,
            "_render_species_project_recovery_deficits_markdown",
            return_value="controlled",
        ),
    ):
        reporting.refresh_animal_adna_foundation(
            data_root=selected,
            aadr_root=tmp_path / "aadr",
            report_root=tmp_path / "reports",
            countries=("Sweden",),
            version="v66",
            species_names=("horse",),
        )
    payload = json.loads(
        (
            selected / "adna/species/equus_caballus/normalized/sample_records.json"
        ).read_text()
    )
    sample = next(item for item in payload["samples"] if item["master_id"] == _SAMPLE)
    assert sample["chronology"]["time_start_bp"] == 4409
    assert sample["coordinates"]["latitude"] == 46.363
    assert row()["chronology_text"] == "4409 BP"
    assert "46.363 N" in str(row()["location_evidence_text"])


def test_refresh_invalidates_same_stat_workbook_and_nested_member(
    tmp_path: Path,
) -> None:
    from io import BytesIO
    import os
    from zipfile import ZIP_STORED

    from bijux_pollenomics.adna.projects.sample_master.tables.workbook import (
        _read_xlsx_member_rows,
        _read_xlsx_rows,
        clear_workbook_caches,
    )

    def workbook(value: str) -> bytes:
        result = BytesIO()
        with ZipFile(result, "w", compression=ZIP_STORED) as archive:
            archive.writestr(
                "xl/workbook.xml",
                '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Sheet1" r:id="r1"/></sheets></workbook>',
            )
            archive.writestr(
                "xl/_rels/workbook.xml.rels",
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="r1" Target="worksheets/sheet1.xml"/></Relationships>',
            )
            archive.writestr(
                "xl/worksheets/sheet1.xml",
                f'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row><c><v>{value}</v></c></row></sheetData></worksheet>',
            )
        return result.getvalue()

    direct = tmp_path / "source.xlsx"
    nested = tmp_path / "bundle.zip"

    def write(value: str) -> None:
        payload = workbook(value)
        direct.write_bytes(payload)
        with ZipFile(nested, "w", compression=ZIP_STORED) as archive:
            archive.writestr("source.xlsx", payload)

    write("4408")
    assert _read_xlsx_rows(direct, sheet_name="Sheet1") == (("4408",),)
    assert _read_xlsx_member_rows(
        nested, member_name="source.xlsx", sheet_name="Sheet1"
    ) == (("4408",),)
    before = [
        (p.stat().st_size, p.stat().st_atime_ns, p.stat().st_mtime_ns)
        for p in (direct, nested)
    ]
    write("4409")
    for path, (size, atime, mtime) in zip((direct, nested), before, strict=True):
        assert path.stat().st_size == size
        os.utime(path, ns=(atime, mtime))
    assert _read_xlsx_rows(direct, sheet_name="Sheet1") == (("4408",),)
    assert _read_xlsx_member_rows(
        nested, member_name="source.xlsx", sheet_name="Sheet1"
    ) == (("4408",),)
    clear_workbook_caches()
    assert _read_xlsx_rows(direct, sheet_name="Sheet1") == (("4409",),)
    assert _read_xlsx_member_rows(
        nested, member_name="source.xlsx", sheet_name="Sheet1"
    ) == (("4409",),)


def test_direct_normalization_refreshes_same_stat_workbook(tmp_path: Path) -> None:
    import os

    selected, changed = tmp_path / "selected", tmp_path / "changed"
    _make_root(selected, changed=False)
    _make_root(changed, changed=True)
    workbook = selected / _SOURCE / _WORKBOOK
    original = workbook.stat()
    bundle = build_species_normalization_bundle("horse", output_root=selected)
    sample = next(row for row in bundle.sample_records if row.master_id == _SAMPLE)
    assert sample.chronology.time_start_bp == 4408
    content = (changed / _SOURCE / _WORKBOOK).read_bytes()
    assert len(content) <= original.st_size
    workbook.write_bytes(content + bytes(original.st_size - len(content)))
    os.utime(workbook, ns=(original.st_atime_ns, original.st_mtime_ns))
    bundle = build_species_normalization_bundle("horse", output_root=selected)
    sample = next(row for row in bundle.sample_records if row.master_id == _SAMPLE)
    assert sample.chronology.time_start_bp == 4409
    assert sample.coordinates.latitude == 46.363
