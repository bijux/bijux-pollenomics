"""Retained sheep source dates cannot inherit a project-wide method."""

from collections.abc import Iterator
from hashlib import sha256
import os
from pathlib import Path

import pytest

from bijux_pollenomics.adna.domain.chronology_epoch import source_bound_chronology_epoch
from bijux_pollenomics.adna.projects.evidence.chronology.resolution import (
    _resolve_chronology_source,
)
from bijux_pollenomics.adna.projects.sample_master.tables.sheep import (
    _build_sheep_table_rows,
)
from bijux_pollenomics.adna.projects.sample_master.tables.workbook import (
    _read_xlsx_member_rows,
)
from bijux_pollenomics.adna.sources.archive import build_archive_project_catalog
from bijux_pollenomics.adna.species.definitions import resolve_species_definition


@pytest.fixture
def source_bound_epoch() -> Iterator[None]:
    with source_bound_chronology_epoch():
        yield


@pytest.mark.skipif(
    not os.environ.get("BIJUX_SHEEP_SOURCE"), reason="retained source not selected"
)
@pytest.mark.usefixtures("source_bound_epoch")
def test_retained_sheep_missing_and_period_dates_do_not_inherit_method() -> None:
    path = Path(os.environ["BIJUX_SHEEP_SOURCE"])
    assert (
        sha256(path.read_bytes()).hexdigest()
        == "a4f7d6f164c534daa2ef7bf2e214a66b39a9e7d2005cc27e4bf170b8119a376d"
    )
    project = next(
        p
        for p in build_archive_project_catalog()
        if p.project_accession == "PRJEB36540"
    )
    rows = _build_sheep_table_rows(
        species=resolve_species_definition("Ovis aries"),
        project=project,
        source_path=str(path),
        table_locator_prefix="Sheet1",
        header_row_index=2,
        rows=_read_xlsx_member_rows(
            path, member_name="Supplementary_Data_1.xlsx", sheet_name="Sheet1"
        ),
        sample_label_key="Lab ID",
        locality_key="Archaeological Site",
        chronology_key="Date",
    )
    for source, expected in (
        ("-", "unresolved"),
        ("Epipaleolithic", "broad_period_label"),
    ):
        selected = [row for row in rows if row.chronology_text == source]
        assert len(selected) == 4
        for row in selected:
            result = _resolve_chronology_source(
                master_row=row,
                site_row=None,
                dating_basis="mixed_radiocarbon_and_archaeological_context",
            )
            assert result.chronology_evidence_class == expected
            assert (result.time_start_bp, result.time_end_bp) == (None, None)
