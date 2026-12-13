"""FASTQ file and byte inventories cannot lose their source positions."""

import pytest

from bijux_pollenomics.adna.sources.archive.ena import (
    AdnaEnaQuery,
    AdnaEnaRecord,
    parse_ena_filereport_tsv,
)

HEADER = "study_accession\tsample_accession\texperiment_accession\trun_accession\tfastq_ftp\tfastq_bytes\n"
QUERY = AdnaEnaQuery(projects=("PRJEB1",), samples=(), extra_accessions=())


def parse(files: str, sizes: str) -> AdnaEnaRecord:
    return parse_ena_filereport_tsv(
        HEADER + f"PRJEB1\tSAMEA1\tERX1\tERR1\t{files}\t{sizes}\n", QUERY
    )[0]


def parse_analysis(files: str, sizes: str) -> AdnaEnaRecord:
    header = "study_accession\tsample_accession\texperiment_accession\tanalysis_accession\tfastq_ftp\tfastq_bytes\n"
    query = AdnaEnaQuery(
        projects=("PRJEB1",), samples=(), extra_accessions=(), result_kind="analysis"
    )
    return parse_ena_filereport_tsv(
        header + f"PRJEB1\tSAMEA1\tERX1\tERZ1\t{files}\t{sizes}\n", query
    )[0]


@pytest.mark.parametrize(
    "files,sizes",
    [
        ("a.fastq;b.fastq;", "10;;30"),
        ("a.fastq;;b.fastq", "10;30"),
        (";a.fastq;b.fastq", "10;30"),
        ("a.fastq;b.fastq", "10;;30"),
        ("a.fastq;b.fastq", ";10;30"),
        ("a.fastq;b.fastq", "10;30;"),
        (";", ""),
        ("a.fastq;b.fastq", ";"),
        ("", "0"),
    ],
)
def test_partial_or_unmatched_fastq_inventories_refuse(files: str, sizes: str) -> None:
    with pytest.raises(ValueError, match="row 2.*(fastq|FASTQ)"):
        parse(files, sizes)


def test_complete_inventory_preserves_zero_and_unknown_sizes() -> None:
    complete = parse("a.fastq;b.fastq", "0;30")
    assert complete.fastq_ftp == ("a.fastq", "b.fastq")
    assert complete.fastq_bytes == (0, 30)
    unknown = parse("a.fastq;b.fastq", "")
    assert unknown.fastq_ftp == ("a.fastq", "b.fastq")
    assert unknown.fastq_bytes == ()
    absent = parse("", "")
    assert absent.fastq_ftp == ()
    assert absent.fastq_bytes == ()


def test_required_fastq_inventory_keeps_positions_and_missingness() -> None:
    """Reject ambiguous slots while keeping absent sizes and a measured zero distinct."""
    for parser in (parse, parse_analysis):
        for files, sizes in (
            ("a.fastq;b.fastq;", "10;;30"),
            ("a.fastq;;b.fastq", "10;30"),
            ("a.fastq;b.fastq", "10;;30"),
            ("", "0"),
        ):
            with pytest.raises(ValueError, match="row 2.*(fastq|FASTQ)"):
                parser(files, sizes)
        complete = parser("a.fastq;b.fastq", "0;30")
        assert complete.fastq_ftp == ("a.fastq", "b.fastq")
        assert complete.fastq_bytes == (0, 30)
        assert parser("a.fastq;b.fastq", "").fastq_bytes == ()
        absent = parser("", "")
        assert absent.fastq_ftp == ()
        assert absent.fastq_bytes == ()
    no_optional = (
        "study_accession\tsample_accession\texperiment_accession\tanalysis_accession\n"
        "PRJEB1\tSAMEA1\tERX1\tERZ1\n"
    )
    analysis_query = AdnaEnaQuery(
        projects=("PRJEB1",), samples=(), extra_accessions=(), result_kind="analysis"
    )
    [analysis] = parse_ena_filereport_tsv(no_optional, analysis_query)
    assert analysis.fastq_ftp == ()
    assert analysis.fastq_bytes == ()
