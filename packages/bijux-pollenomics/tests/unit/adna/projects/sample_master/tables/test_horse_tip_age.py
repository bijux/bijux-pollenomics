"""Elapsed horse tip ages retain their source scale rather than becoming BP."""

from collections.abc import Iterator
from hashlib import sha256
import os
from pathlib import Path

import pytest

from bijux_pollenomics.adna.domain.chronology_epoch import source_bound_chronology_epoch
from bijux_pollenomics.adna.projects.evidence.chronology.resolution import (
    _resolve_chronology_source,
)
from bijux_pollenomics.adna.projects.sample_master import AdnaProjectSampleMasterRow
from bijux_pollenomics.adna.projects.sample_master.tables.horse_panels import (
    _build_horse_panel_context_rows,
)
from bijux_pollenomics.adna.projects.sample_master.tables.workbook import (
    _read_xlsx_rows,
)
from bijux_pollenomics.adna.sources.archive import build_archive_project_catalog
from bijux_pollenomics.adna.species.definitions import resolve_species_definition
from bijux_pollenomics.adna.workflow.normalization import normalize_chronology_text


@pytest.fixture
def source_bound_epoch() -> Iterator[None]:
    with source_bound_chronology_epoch():
        yield


def build(rows: tuple[tuple[str, ...], ...]) -> tuple[AdnaProjectSampleMasterRow, ...]:
    project = next(
        p
        for p in build_archive_project_catalog()
        if p.project_accession == "PRJEB22390"
    )
    return _build_horse_panel_context_rows(
        species=resolve_species_definition("Equus caballus"),
        project=project,
        source_path="aao3297_tables15.xlsx",
        rows=rows,
    )


@pytest.mark.usefixtures("source_bound_epoch")
def test_tip_age_text_retains_header_and_cannot_become_bp() -> None:
    rows = build(
        (
            (),
            (
                "Sample name",
                "Accession / Registration number",
                "Reference",
                "Tip Age (years ago)",
            ),
            ("Botai 1", "A1", "This study", "5,500"),
        )
    )
    assert len(rows) == 1
    assert rows[0].chronology_text == "Tip Age (years ago): 5,500"
    result = _resolve_chronology_source(
        master_row=rows[0], site_row=None, dating_basis="radiocarbon"
    )
    assert result.chronology_evidence_class == "unresolved"
    assert (result.time_start_bp, result.time_end_bp) == (None, None)
    control = normalize_chronology_text("5500 BP")
    assert (control.time_start_bp, control.time_end_bp) == (5500, 5500)


@pytest.mark.skipif(
    not os.environ.get("BIJUX_HORSE_PANEL_SOURCE"),
    reason="retained workbook not selected",
)
@pytest.mark.usefixtures("source_bound_epoch")
def test_retained_horse_panel_ages_remain_unresolved() -> None:
    path = Path(os.environ["BIJUX_HORSE_PANEL_SOURCE"])
    assert (
        sha256(path.read_bytes()).hexdigest()
        == "a5c81d6140129165b6606b77e22a787e47cebe93b7c40652b8228aead0e8b336"
    )
    source = _read_xlsx_rows(path, sheet_name="Sheet1")
    fields = {value: index for index, value in enumerate(source[1])}
    native = {
        row[fields["Accession / Registration number"]]: row[
            fields["Tip Age (years ago)"]
        ]
        for row in source[2:]
        if row[fields["Sample name"]]
        and row[fields["Accession / Registration number"]]
        and row[fields["Reference"]] == "This study"
    }
    rows = build(source)
    assert len(rows) == 42
    for row in rows:
        assert (
            row.chronology_text
            == f"Tip Age (years ago): {native[row.archive_native_sample_id]}"
        )
        result = _resolve_chronology_source(
            master_row=row, site_row=None, dating_basis="radiocarbon"
        )
        assert result.chronology_evidence_class == "unresolved"
        assert (result.time_start_bp, result.time_end_bp) == (None, None)
