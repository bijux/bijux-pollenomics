"""ENA selectors apply to their declared native accession fields."""

import pytest

from bijux_pollenomics.adna.sources.archive.ena import (
    AdnaEnaQuery,
    parse_ena_filereport_tsv,
)


@pytest.mark.parametrize(
    "kind,terminal", [("read_run", "run_accession"), ("analysis", "analysis_accession")]
)
def test_project_and_sample_selectors_require_native_fields(
    kind: str, terminal: str
) -> None:
    query = AdnaEnaQuery(
        projects=("PRJEB1",), samples=("SAMEA1",), extra_accessions=(), result_kind=kind
    )
    header = f"study_accession\tsample_accession\texperiment_accession\t{terminal}\n"
    text = header + (
        "PRJEB1\tSAMEA1\tERX1\tERR1\n"
        "PRJEB2\tSAMEA1\tERX2\tPRJEB1\n"
        "PRJEB1\tSAMEA2\tSAMEA1\tERR3\n"
        "PRJEB2\tSAMEA2\tERX4\tERR4\n"
    )
    rows = parse_ena_filereport_tsv(text, query)
    assert len(rows) == 1
    assert (rows[0].study_accession, rows[0].sample_accession) == ("PRJEB1", "SAMEA1")


@pytest.mark.parametrize(
    "kind,terminal", [("read_run", "run_accession"), ("analysis", "analysis_accession")]
)
def test_extra_accessions_keep_any_field_override(kind: str, terminal: str) -> None:
    query = AdnaEnaQuery(
        projects=("PRJEB1",),
        samples=("SAMEA1",),
        extra_accessions=("ERR99",),
        result_kind=kind,
    )
    header = f"study_accession\tsample_accession\texperiment_accession\t{terminal}\n"
    text = header + "PRJEB2\tSAMEA2\tERX2\tERR99\nPRJEB2\tSAMEA2\tERX2\tERR98\n"
    rows = parse_ena_filereport_tsv(text, query)
    assert len(rows) == 1
    assert (
        rows[0].run_accession if kind == "read_run" else rows[0].analysis_accession
    ) == "ERR99"


def test_single_selector_and_exact_no_alias() -> None:
    header = "study_accession\tsample_accession\texperiment_accession\trun_accession\n"
    text = header + "PRJEB1\tSAMEA1\tERX1\tERR1\nERP1\tSAMEA2\tERX2\tERR2\n"
    project = AdnaEnaQuery(projects=(" PRJEB1 ",), samples=(), extra_accessions=())
    sample = AdnaEnaQuery(projects=(), samples=("SAMEA2",), extra_accessions=())
    assert [row.run_accession for row in parse_ena_filereport_tsv(text, project)] == [
        "ERR1"
    ]
    assert [row.run_accession for row in parse_ena_filereport_tsv(text, sample)] == [
        "ERR2"
    ]


@pytest.mark.parametrize(
    "kind,terminal", [("read_run", "run_accession"), ("analysis", "analysis_accession")]
)
@pytest.mark.parametrize("position", range(4))
def test_extra_accession_can_match_each_native_field(
    kind: str, terminal: str, position: int
) -> None:
    fields = ["PRJEB2", "SAMEA2", "ERX2", "ERR2"]
    fields[position] = "TARGET"
    query = AdnaEnaQuery(
        projects=("PRJEB1",),
        samples=("SAMEA1",),
        extra_accessions=("TARGET",),
        result_kind=kind,
    )
    header = f"study_accession\tsample_accession\texperiment_accession\t{terminal}\n"
    assert len(parse_ena_filereport_tsv(header + "\t".join(fields) + "\n", query)) == 1


def test_required_native_selector_ownership_and_extra_override() -> None:
    """Both result kinds distinguish native selector fields from extra accessions."""
    for kind, terminal in (
        ("read_run", "run_accession"),
        ("analysis", "analysis_accession"),
    ):
        header = (
            f"study_accession\tsample_accession\texperiment_accession\t{terminal}\n"
        )
        text = header + (
            "PRJEB1\tSAMEA1\tERX1\tERR1\n"
            "PRJEB2\tSAMEA1\tERX2\tPRJEB1\n"
            "PRJEB1\tSAMEA2\tSAMEA1\tERR3\n"
            "PRJEB2\tSAMEA2\tERX4\tERR99\n"
        )
        query = AdnaEnaQuery(
            projects=("PRJEB1",),
            samples=("SAMEA1",),
            extra_accessions=(),
            result_kind=kind,
        )
        assert len(parse_ena_filereport_tsv(text, query)) == 1
        with_extra = AdnaEnaQuery(
            projects=("PRJEB1",),
            samples=("SAMEA1",),
            extra_accessions=("ERR99",),
            result_kind=kind,
        )
        rows = parse_ena_filereport_tsv(text, with_extra)
        assert [(row.study_accession, row.sample_accession) for row in rows] == [
            ("PRJEB1", "SAMEA1"),
            ("PRJEB2", "SAMEA2"),
        ]
