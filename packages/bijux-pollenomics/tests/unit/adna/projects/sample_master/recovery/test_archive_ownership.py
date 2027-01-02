"""Archive row shape and source owner admission through the sample master."""

from pathlib import Path

import pytest

from bijux_pollenomics.adna.projects.sample_master.archive import (
    _build_archive_sample_accession_lookup,
)
from bijux_pollenomics.adna.projects.sample_master.service import (
    build_project_sample_master_rows,
)


def _archive(root: Path, project: str, text: str) -> None:
    path = (
        root
        / "adna/governance/source_library/projects"
        / project
        / "archive_metadata.html"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_public_master_requires_rectangular_project_owned_rows(tmp_path: Path) -> None:
    project = "PRJEB30282"
    header = "study_accession\tsample_accession\ttax_id\tscientific_name\n"
    _archive(tmp_path, project, header + f"{project}\tSAMEA1\t\t\n")
    rows = build_project_sample_master_rows(tmp_path, project)
    assert len(rows) == 1
    assert rows[0].archive_native_sample_id == "SAMEA1"
    assert rows[0].sample_identity_resolution == "final"
    for source in (
        (
            "study_accession\tsample_accession\tsample_accession\n"
            f"{project}\tSAMEA1\tSAMEA2\n"
        ),
        header + f"{project}\tSAMEA1\n",
        header + "PRJEB999999\tSAMEA1\t\t\n",
        "sample_accession\ttax_id\nSAMEA1\t\n",
    ):
        _archive(tmp_path, project, source)
        with pytest.raises(ValueError):
            build_project_sample_master_rows(tmp_path, project)


def test_optional_columns_may_be_absent_but_owner_cannot_be_inferred(
    tmp_path: Path,
) -> None:
    project = "PRJEB30282"
    _archive(
        tmp_path, project, "study_accession\tsample_accession\nPRJEB30282\tSAMEA1\n"
    )
    rows = build_project_sample_master_rows(tmp_path, project)
    assert len(rows) == 1
    assert rows[0].archive_native_sample_id == "SAMEA1"
    _archive(
        tmp_path, project, "study_accession\tsample_accession\nPRJEB999999\tSAMEA1\n"
    )
    with pytest.raises(ValueError, match="unverified study ownership"):
        build_project_sample_master_rows(tmp_path, project)


def test_filename_owner_sets_refuse_conflicts_in_both_orders(tmp_path: Path) -> None:
    project = "PRJEB44430"
    header = "study_accession\tsample_accession\tsubmitted_ftp\n"
    first = f"{project}\tSAMEA1\tftp://example.org/Alpha_E1.fastq.gz\n"
    duplicate = f"{project}\tSAMEA1\tftp://example.org/Alpha_i2.fastq.gz\n"
    second = f"{project}\tSAMEA2\tftp://example.org/Alpha_E2.fastq.gz\n"
    _archive(tmp_path, project, header + first + duplicate)
    assert _build_archive_sample_accession_lookup(tmp_path, project) == {
        "alpha": "SAMEA1"
    }
    for rows in (first + second, second + first):
        _archive(tmp_path, project, header + rows)
        with pytest.raises(ValueError, match="SAMEA1.*SAMEA2"):
            _build_archive_sample_accession_lookup(tmp_path, project)


def test_public_horse_builder_refuses_conflicting_archive_owners(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from types import SimpleNamespace

    from bijux_pollenomics.adna.projects.sample_master import species_supplements

    project = "PRJEB44430"
    workbook = tmp_path / "supplementary/41586_2021_4018_MOESM5_ESM.xlsx"
    workbook.parent.mkdir(parents=True)
    workbook.touch()
    monkeypatch.setattr(
        species_supplements,
        "_paper_row_by_project",
        lambda *_: SimpleNamespace(
            expected_supplementary_artifacts=(
                "data/supplementary/41586_2021_4018_MOESM5_ESM.xlsx",
            )
        ),
    )
    monkeypatch.setattr(
        species_supplements,
        "_read_xlsx_rows",
        lambda *_, **__: (
            (),
            (),
            (),
            (),
            ("SampleName", "Publication"),
            ("Alpha", "this study"),
        ),
    )
    header = "study_accession\tsample_accession\tsubmitted_ftp\n"
    first = f"{project}\tSAMEA1\tftp://example.org/Alpha_E1.fastq.gz\n"
    second = f"{project}\tSAMEA2\tftp://example.org/Alpha_E2.fastq.gz\n"
    _archive(tmp_path, project, header + first + first)
    result = build_project_sample_master_rows(tmp_path, project)
    assert len(result) == 1
    assert result[0].archive_native_sample_id == "SAMEA1"
    assert result[0].sample_identity_resolution == "final"
    for rows in (first + second, second + first):
        _archive(tmp_path, project, header + rows)
        with pytest.raises(ValueError, match="SAMEA1.*SAMEA2"):
            build_project_sample_master_rows(tmp_path, project)
    unowned = f"{project}\t\tftp://example.org/Alpha_E2.fastq.gz\n"
    for rows in (first + unowned, unowned + first):
        _archive(tmp_path, project, header + rows)
        with pytest.raises(ValueError, match="unresolved sample ownership.*alpha"):
            build_project_sample_master_rows(tmp_path, project)
    _archive(tmp_path, project, header + unowned)
    [without_archive_accession] = build_project_sample_master_rows(tmp_path, project)
    assert not without_archive_accession.archive_native_sample_id
    unrelated = f"{project}\t\tftp://example.org/Beta_E1.fastq.gz\n"
    _archive(tmp_path, project, header + first + unrelated)
    [resolved] = build_project_sample_master_rows(tmp_path, project)
    assert resolved.archive_native_sample_id == "SAMEA1"


def test_ncbi_fallback_remains_experiment_only_and_unverified(tmp_path: Path) -> None:
    project = "PRJEB30282"
    _archive(tmp_path, project, '<a href="/sra/SRX123[accn]">Example</a>')
    rows = build_project_sample_master_rows(tmp_path, project)
    assert len(rows) == 1
    assert rows[0].archive_native_experiment_id == "SRX123"
    assert rows[0].archive_native_sample_id == ""
    assert rows[0].source_native_identity_kind == "sequencing_experiment_accession"
    assert rows[0].sample_identity_resolution == "provisional"


def test_ncbi_duplicate_experiment_label_conflicts_never_choose_by_order(
    tmp_path: Path,
) -> None:
    project = "PRJEB30282"
    first = '<a href="/sra/SRX123[accn]">Example A</a>'
    second = '<a href="/sra/SRX123[accn]">Example B</a>'
    _archive(tmp_path, project, first + first)
    rows = build_project_sample_master_rows(tmp_path, project)
    assert len(rows) == 1
    assert rows[0].archive_native_experiment_id == "SRX123"
    assert rows[0].sample_identity_resolution == "provisional"
    for source in (first + second, second + first):
        _archive(tmp_path, project, source)
        with pytest.raises(ValueError, match="SRX123.*conflicting source labels"):
            build_project_sample_master_rows(tmp_path, project)


def test_archive_owner_and_filename_lookup_refuse_invalid_utf8(tmp_path: Path) -> None:
    project = "PRJEB44430"
    header = b"study_accession\tsample_accession\tsubmitted_ftp\n"
    source = (
        tmp_path
        / "adna/governance/source_library/projects"
        / project
        / "archive_metadata.html"
    )
    source.parent.mkdir(parents=True)
    from bijux_pollenomics.adna.projects.registry.archive_samples import (
        read_archive_project_samples,
    )

    for row in (
        b"PRJEB44430\xff\tSAMEA1\tftp://example.org/Alpha_E1.fastq.gz\n",
        b"PRJEB44430\tSAMEA1\xff\tftp://example.org/Alpha_E1.fastq.gz\n",
        b"PRJEB44430\tSAMEA1\tftp://example.org/Al\xffpha_E1.fastq.gz\n",
    ):
        source.write_bytes(header + row)
        with pytest.raises(UnicodeDecodeError):
            read_archive_project_samples(source, expected_project=project)
        with pytest.raises(UnicodeDecodeError):
            _build_archive_sample_accession_lookup(tmp_path, project)
    source.write_bytes(
        header + b"PRJEB44430\tSAMEA1\tftp://example.org/Alpha_E1.fastq.gz\n"
    )
    assert _build_archive_sample_accession_lookup(tmp_path, project) == {
        "alpha": "SAMEA1"
    }
