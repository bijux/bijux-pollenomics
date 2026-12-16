"""Qualify a selected horse BP estimate using its own source row."""

from collections.abc import Iterator
from hashlib import sha256
import os
from pathlib import Path

import pytest

from bijux_pollenomics.adna.domain.chronology_epoch import source_bound_chronology_epoch
from bijux_pollenomics.adna.projects.evidence.chronology.resolution import (
    _resolve_chronology_source,
)
from bijux_pollenomics.adna.projects.sample_master.tables.horse_nature import (
    _build_horse_nature_rows,
)
from bijux_pollenomics.adna.projects.sample_master.tables.workbook import (
    _read_xlsx_rows,
)
from bijux_pollenomics.adna.sources.archive import build_archive_project_catalog
from bijux_pollenomics.adna.species.definitions import resolve_species_definition


@pytest.fixture
def source_bound_epoch() -> Iterator[None]:
    with source_bound_chronology_epoch():
        yield


@pytest.mark.usefixtures("source_bound_epoch")
def test_horse_context_and_documented_dating_stay_source_bound() -> None:
    project = next(
        p
        for p in build_archive_project_catalog()
        if p.project_accession == "PRJEB44430"
    )
    headers = (
        "SampleName",
        "Publication",
        "AgeEstimate (BP)",
        "Context",
        "UCIAMS",
        "14C (uncal BP)",
        "±",
        "From",
        "To",
    )
    table = (
        (),
        (),
        (),
        (),
        headers,
        ("century", "this study", "2600", "7th century BCE", "-", "-", "-", "-", "-"),
        (
            "death",
            "this study",
            "82",
            "museum specimen, date of death = 1,868 CE",
            "-",
            "-",
            "-",
            "-",
            "-",
        ),
        (
            "dated",
            "this study",
            "3052",
            "site",
            "190001",
            "2900",
            "15",
            "-1191",
            "-1012",
        ),
        ("missing", "this study", "100", "site", "-", "-", "-", "-", "-"),
        ("outside", "this study", "1000", "site", "19", "2900", "15", "-1191", "-1012"),
        (
            "reversed",
            "this study",
            "13750",
            "site",
            "19",
            "2900",
            "15",
            "12896",
            "-12090",
        ),
        ("year-zero", "this study", "100", "site", "19", "2900", "15", "0", "100"),
        (
            "negative-error",
            "this study",
            "100",
            "site",
            "19",
            "100",
            "-5",
            "-100",
            "-50",
        ),
        (
            "indirect",
            "this study",
            "100",
            "not directly radiocarbon dated",
            "19",
            "100",
            "5",
            "-100",
            "-50",
        ),
    )
    rows = _build_horse_nature_rows(
        species=resolve_species_definition("Equus caballus"),
        project=project,
        source_path="table.xlsx",
        rows=table,
        archive_sample_labels={},
    )
    assert [
        (r.chronology_text, r.chronology_evidence_class, r.chronology_precision_posture)
        for r in rows
    ] == [
        ("2600 BP", "archaeological_context_date", "contextual_interval"),
        ("82 BP", "historical_or_recent_date", "sample_precise_point"),
        ("3052 BP", "direct_radiocarbon_date", "sample_approximate_or_modeled"),
        ("100 BP", "unresolved", "unresolved"),
        ("1000 BP", "unresolved", "unresolved"),
        ("13750 BP", "unresolved", "unresolved"),
        ("100 BP", "unresolved", "unresolved"),
        ("100 BP", "unresolved", "unresolved"),
        ("100 BP", "unresolved", "unresolved"),
    ]
    for row in rows:
        resolved = _resolve_chronology_source(
            master_row=row,
            site_row=None,
            dating_basis="mixed_radiocarbon_and_archaeological_context",
        )
        assert resolved.chronology_evidence_class == row.chronology_evidence_class
        assert resolved.chronology_precision_posture == row.chronology_precision_posture


@pytest.mark.skipif(
    not os.environ.get("BIJUX_HORSE_NATURE_SOURCE"),
    reason="retained workbook not selected",
)
@pytest.mark.usefixtures("source_bound_epoch")
def test_retained_century_death_and_dated_controls() -> None:
    path = Path(os.environ["BIJUX_HORSE_NATURE_SOURCE"])
    assert (
        sha256(path.read_bytes()).hexdigest()
        == "e6367f3a2b877d7940e520dd90bc3066b9530b7dac738de5b35ade9ba4a91640"
    )
    project = next(
        p
        for p in build_archive_project_catalog()
        if p.project_accession == "PRJEB44430"
    )
    rows = _build_horse_nature_rows(
        species=resolve_species_definition("Equus caballus"),
        project=project,
        source_path=str(path),
        rows=_read_xlsx_rows(path, sheet_name="SI Table 1"),
        archive_sample_labels={},
    )
    assert len(rows) == 264
    by_name = {row.preferred_sample_label: row for row in rows}
    assert (
        by_name["Arz15_Rus_m650"].chronology_text,
        by_name["Arz15_Rus_m650"].chronology_precision_posture,
    ) == ("2600 BP", "contextual_interval")
    assert (
        by_name["Tarpan_Ukr_1868"].chronology_text,
        by_name["Tarpan_Ukr_1868"].chronology_evidence_class,
        by_name["Tarpan_Ukr_1868"].chronology_precision_posture,
    ) == ("82 BP", "historical_or_recent_date", "sample_precise_point")
    assert (
        by_name["SAGS27_Ira_m1102"].chronology_evidence_class
        == "direct_radiocarbon_date"
    )
