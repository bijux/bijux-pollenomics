"""ENA analysis metadata uses the provider's submitted-file fields."""

from bijux_pollenomics.adna.sources.archive.ena import (
    AdnaEnaQuery,
    build_ena_filereport_url,
    parse_ena_filereport_tsv,
)


def test_analysis_request_and_alignment_without_experiment() -> None:
    url = build_ena_filereport_url("ERZ29439165", "analysis")
    assert "submitted_format" in url
    assert "bam_ftp" not in url
    query = AdnaEnaQuery(
        projects=("PRJEB107655",),
        samples=(),
        extra_accessions=(),
        result_kind="analysis",
    )
    tsv = (
        "analysis_accession\tstudy_accession\tsample_accession\texperiment_accession\t"
        "analysis_type\tsubmitted_format\tsubmitted_ftp\n"
        "ERZ29439165\tPRJEB107655\tSAMEA113578341\t\tREFERENCE_ALIGNMENT\tBAM\t"
        "ftp.example.org/alignment.bam\n"
    )
    (record,) = parse_ena_filereport_tsv(tsv, query)
    assert record.analysis_accession == "ERZ29439165"
    assert record.experiment_accession is None
    assert record.submitted_ftp == ("ftp.example.org/alignment.bam",)
    assert record.bam_ftp == ()
    assert record.submitted_format == ("BAM",)
    assert "submitted_format" not in record.as_dict()
    assert record.as_dict(include_source_metadata=True)["submitted_format"] == ["BAM"]


def test_analysis_multiple_samples_remain_one_source_record() -> None:
    text = (
        "analysis_accession\tstudy_accession\tsample_accession\texperiment_accession\n"
        "ERZ1\tPRJEB1\tSAMEA1;SAMEA2\t\n"
    )
    selected = AdnaEnaQuery(
        projects=("PRJEB1",),
        samples=("SAMEA2",),
        extra_accessions=(),
        result_kind="analysis",
    )
    (record,) = parse_ena_filereport_tsv(text, selected)
    assert record.sample_accession is None
    import pytest

    with pytest.raises(ValueError, match="requires source metadata"):
        record.as_dict()
    assert record.sample_accessions == ("SAMEA1", "SAMEA2")
    assert record.as_dict(include_source_metadata=True)["sample_accessions"] == [
        "SAMEA1",
        "SAMEA2",
    ]
    rejected = AdnaEnaQuery(
        projects=("PRJEB1",),
        samples=("SAMEA3",),
        extra_accessions=(),
        result_kind="analysis",
    )
    assert not parse_ena_filereport_tsv(text, rejected)


def test_analysis_fields_follow_captured_provider_schema() -> None:
    from pathlib import Path

    from bijux_pollenomics.adna.sources.archive.ena.filereport import _filereport_fields

    # ENA returnFields?result=analysis, captured 2026-12-30.
    schema = Path(__file__).with_name("fixtures") / "analysis-return-fields.txt"
    names = set(schema.read_text().splitlines())
    assert set(_filereport_fields("analysis")) == names


def test_captured_alignment_serializes_source_format_explicitly() -> None:
    import json
    from pathlib import Path

    # ENA filereport for ERZ29439165, captured 2026-12-30.
    source = Path(__file__).with_name("fixtures") / "analysis-reference-alignment.tsv"
    query = AdnaEnaQuery(
        projects=("PRJEB107655",),
        samples=(),
        extra_accessions=(),
        result_kind="analysis",
    )
    (record,) = parse_ena_filereport_tsv(source.read_text(), query)
    legacy = json.loads(json.dumps(record.as_dict()))
    qualified = json.loads(json.dumps(record.as_dict(include_source_metadata=True)))
    assert qualified.pop("submitted_format") == ["BAM"]
    assert qualified.pop("sample_accessions") == ["SAMEA113578341"]
    assert qualified == legacy
    assert legacy["analysis_accession"] == "ERZ29439165"
    assert legacy["experiment_accession"] is None
    assert legacy["submitted_ftp"][0].endswith(".bam")


def test_archive_catalog_analysis_link_uses_supported_fields() -> None:
    from urllib.parse import parse_qs, urlsplit

    from bijux_pollenomics.adna.sources.archive.catalog import (
        build_archive_project_catalog,
    )

    (entry,) = (
        row
        for row in build_archive_project_catalog()
        if row.project_accession == "PRJEB55549"
    )
    query = parse_qs(urlsplit(entry.metadata_url).query)
    assert query["result"] == ["analysis"]
    assert "bam_ftp" not in query["fields"][0].split(",")
    assert "submitted_format" in query["fields"][0].split(",")


def test_provider_multifile_declarations_preserve_order_without_inferred_pairing() -> (
    None
):
    from pathlib import Path

    path = Path(__file__).with_name("fixtures") / "analysis-multifile.tsv"
    query = AdnaEnaQuery(
        projects=("PRJEB37886",),
        samples=(),
        extra_accessions=(),
        result_kind="analysis",
    )
    (record,) = parse_ena_filereport_tsv(path.read_text(), query)
    assert record.submitted_format == ("FASTA", "CHROMOSOME_LIST")
    assert len(record.submitted_ftp) == 2
    assert record.bam_ftp == ()
    assert record.as_dict(include_source_metadata=True)["submitted_format"] == [
        "FASTA",
        "CHROMOSOME_LIST",
    ]


def test_mismatched_format_count_is_not_converted_into_file_assignments() -> None:
    query = AdnaEnaQuery(
        projects=("PRJEB1",), samples=(), extra_accessions=(), result_kind="analysis"
    )
    text = (
        "analysis_accession\tstudy_accession\tsample_accession\texperiment_accession\tsubmitted_format\tsubmitted_ftp\n"
        "ERZ1\tPRJEB1\tSAMEA1\t\tBAM\tftp.example/a;ftp.example/b\n"
    )
    (record,) = parse_ena_filereport_tsv(text, query)
    assert record.submitted_format == ("BAM",)
    assert record.submitted_ftp == ("ftp.example/a", "ftp.example/b")
    assert record.bam_ftp == ()


def test_analysis_refuses_empty_submitted_file_position() -> None:
    import pytest

    query = AdnaEnaQuery(
        projects=("PRJEB1",), samples=(), extra_accessions=(), result_kind="analysis"
    )
    text = (
        "analysis_accession\tstudy_accession\tsample_accession\texperiment_accession\tsubmitted_format\tsubmitted_ftp\n"
        "ERZ1\tPRJEB1\tSAMEA1\t\tBAM;FASTA\tftp.example/a;;ftp.example/c\n"
    )
    with pytest.raises(ValueError, match="empty submitted_ftp position"):
        parse_ena_filereport_tsv(text, query)


def test_captured_catalog_project_keeps_each_multi_sample_analysis_intact() -> None:
    import csv
    from pathlib import Path

    # ENA filereport for PRJEB55549, captured 2026-12-30; not scientific admission.
    path = Path(__file__).with_name("fixtures") / "analysis-catalog-project.tsv"
    text = path.read_text()
    source = list(csv.DictReader(text.splitlines(), delimiter="\t"))
    query = AdnaEnaQuery(
        projects=("PRJEB55549",),
        samples=(),
        extra_accessions=(),
        result_kind="analysis",
    )
    records = parse_ena_filereport_tsv(text, query)
    assert len(records) == len(source) == 2
    for record, row in zip(records, source, strict=True):
        assert record.analysis_accession == row["analysis_accession"]
        assert record.sample_accession is None
        assert record.sample_accessions == tuple(row["sample_accession"].split(";"))
        assert record.as_dict(include_source_metadata=True)[
            "sample_accessions"
        ] == list(record.sample_accessions)
    sample = records[0].sample_accessions[0]
    selected = AdnaEnaQuery(
        projects=("PRJEB55549",),
        samples=(sample,),
        extra_accessions=(),
        result_kind="analysis",
    )
    expected = [r.analysis_accession for r in records if sample in r.sample_accessions]
    assert [
        r.analysis_accession for r in parse_ena_filereport_tsv(text, selected)
    ] == expected
    missing = AdnaEnaQuery(
        projects=("PRJEB55549",),
        samples=("SAMEA999999999999",),
        extra_accessions=(),
        result_kind="analysis",
    )
    assert parse_ena_filereport_tsv(text, missing) == ()


def test_analysis_duplicate_sample_identity_refuses() -> None:
    import pytest

    text = (
        "analysis_accession\tstudy_accession\tsample_accession\texperiment_accession\n"
        "ERZ1\tPRJEB1\tSAMEA1;SAMEA1\t\n"
    )
    query = AdnaEnaQuery(
        projects=("PRJEB1",), samples=(), extra_accessions=(), result_kind="analysis"
    )
    with pytest.raises(ValueError, match="duplicate sample accessions"):
        parse_ena_filereport_tsv(text, query)


def test_multiple_sample_selectors_preserve_existing_extra_override() -> None:
    import pytest

    header = (
        "analysis_accession\tstudy_accession\tsample_accession\texperiment_accession\n"
    )
    text = header + "ERZ1\tPRJEB1\tSAMEA1;SAMEA2\tERX1\n"
    query = AdnaEnaQuery(
        projects=("PRJEB2",),
        samples=("SAMEA3",),
        extra_accessions=("ERZ1",),
        result_kind="analysis",
    )
    (record,) = parse_ena_filereport_tsv(text, query)
    assert record.sample_accessions == ("SAMEA1", "SAMEA2")
    query = AdnaEnaQuery(
        projects=("PRJEB1",), samples=(), extra_accessions=(), result_kind="analysis"
    )
    with pytest.raises(ValueError, match="empty sample_accession position"):
        parse_ena_filereport_tsv(header + "ERZ1\tPRJEB1\tSAMEA1;;SAMEA2\tERX1\n", query)
