"""Keep malformed source coordinates distinct from the Ginnerup exception."""

from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest

from bijux_pollenomics.adna.projects.sample_master.identity import (
    _parse_gps_coordinate_pair,
)
from bijux_pollenomics.adna.projects.sample_master.models import (
    AdnaProjectSampleMasterRow,
)
from bijux_pollenomics.adna.projects.sample_master.tables.horse_nature import (
    _build_horse_nature_rows,
    _GINNERUP_SOURCE,
)
from bijux_pollenomics.adna.projects.sample_master.tables.workbook import (
    _read_xlsx_rows,
)
from bijux_pollenomics.adna.sources.archive import AdnaArchiveProject
from bijux_pollenomics.adna.species.definitions import AdnaSpeciesDefinition
from bijux_pollenomics.adna.workflow.normalization.primitives import (
    normalize_coordinate_resolution,
)

ROOT = Path(__file__).resolve().parents[8]


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("56.4 W, 10.7 S", ("56.4 W", "10.7 S")),
        ("56.4 E, 10.7 N", ("56.4 E", "10.7 N")),
        ("-56.4, -10.7", ("-56.4", "-10.7")),
        ("56.4 S, 10.7 W", ("-56.4", "-10.7")),
        ("56.4 N, 10.7 E", ("56.4", "10.7")),
    ],
)
def test_wrong_axis_remains_unresolved_while_supported_pairs_remain_numeric(
    raw: str, expected: tuple[str, str]
) -> None:
    actual = _parse_gps_coordinate_pair(raw)
    assert actual == expected
    if " W" in actual[0] or " E" in actual[0] or " N" in actual[1] or " S" in actual[1]:
        with pytest.raises(ValueError):
            normalize_coordinate_resolution(
                latitude_text=actual[0],
                longitude_text=actual[1],
                geographic_basis="source",
            )


def test_retained_ginnerup_exception_binds_source_row_and_literal() -> None:
    path = ROOT / _GINNERUP_SOURCE
    raw = path.read_bytes()
    assert (
        sha256(raw).hexdigest()
        == "e6367f3a2b877d7940e520dd90bc3066b9530b7dac738de5b35ade9ba4a91640"
    )
    rows = _read_xlsx_rows(path, sheet_name="SI Table 1")
    species = cast(
        AdnaSpeciesDefinition,
        SimpleNamespace(latin_name="Equus caballus", common_name="horse"),
    )
    project = cast(AdnaArchiveProject, SimpleNamespace(project_accession="PRJEB44430"))

    def build(
        source: str,
        values: tuple[tuple[str, ...], ...],
        *,
        selected_project: AdnaArchiveProject = project,
    ) -> tuple[AdnaProjectSampleMasterRow, ...]:
        return _build_horse_nature_rows(
            species=species,
            project=selected_project,
            source_path=source,
            rows=values,
            archive_sample_labels={},
        )

    result = build(_GINNERUP_SOURCE, rows)
    targets = [
        row
        for row in result
        if row.sample_lineage_locator in ("SI Table 1!row252", "SI Table 1!row253")
    ]
    assert [row.preferred_sample_label for row in targets] == [
        "DJM130x6_Dan_m3011",
        "DJM613x1_Dan_m2994",
    ]
    assert all(
        (row.latitude_text, row.longitude_text) == ("56.41134", "10.74481")
        for row in targets
    )
    assert all(
        "source longitude 10.74481 N" in row.sample_lineage_excerpt
        and "Ginnerup coordinate exception" in row.sample_lineage_excerpt
        for row in targets
    )
    untrusted = build("other.xlsx", rows)
    other = next(
        row for row in untrusted if row.sample_lineage_locator == "SI Table 1!row252"
    )
    assert other.longitude_text == "10.74481 N"
    assert "Ginnerup coordinate exception" not in other.sample_lineage_excerpt
    changed = list(rows)
    modified = list(changed[251])
    modified[1] = "56.41134 N, 10.74481 S"
    changed[251] = tuple(modified)
    other = next(
        row
        for row in build(_GINNERUP_SOURCE, tuple(changed))
        if row.sample_lineage_locator == "SI Table 1!row252"
    )
    assert other.longitude_text == "10.74481 S"
    assert "Ginnerup coordinate exception" not in other.sample_lineage_excerpt
    different_project = cast(
        AdnaArchiveProject, SimpleNamespace(project_accession="PRJEB00000")
    )
    other = next(
        row
        for row in build(_GINNERUP_SOURCE, rows, selected_project=different_project)
        if row.sample_lineage_locator == "SI Table 1!row252"
    )
    assert other.longitude_text == "10.74481 N"
    changed = list(rows)
    modified = list(changed[251])
    modified[0] = "different-sample"
    changed[251] = tuple(modified)
    other = next(
        row
        for row in build(_GINNERUP_SOURCE, tuple(changed))
        if row.sample_lineage_locator == "SI Table 1!row252"
    )
    assert other.longitude_text == "10.74481 N"
