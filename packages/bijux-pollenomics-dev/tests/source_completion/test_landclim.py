from __future__ import annotations

from pathlib import Path
from zipfile import ZipFile

import pytest

from bijux_pollenomics_dev.source_completion.evidence import EvidenceReader
from bijux_pollenomics_dev.source_completion.landclim import (
    audit_landclim,
    parse_taxonomy,
)

HEADER = "Land-cover types (LCTs),PFT,PFT definition,,Plant taxa/Pollen-morphological types,FSP (m/s),PPE (SD)\n"


def test_group_heading_expansion_is_traceable_and_preserves_raw_parameters() -> None:
    rows = parse_taxonomy(
        HEADER
        + "Open land (OL),GL,Herbs,,Poaceae,0.035,1 (0)\n,,,,Rumex,0.018*,3 (0.2)\n"
    )
    assert rows[1]["source_pft"] == "GL"
    assert rows[1]["pft_heading_row"] == 2
    assert rows[1]["source_row"] == 3
    assert rows[1]["source_fall_speed"] == "0.018*"
    assert rows[1]["review_status"] == "pending_qualified_review"


def test_first_missing_group_cannot_be_guessed() -> None:
    with pytest.raises(ValueError, match="no explicit"):
        parse_taxonomy(HEADER + ",,,,Poaceae,0.035,1 (0)\n")


def test_archive_extra_pft_and_percentage_sum_remain_explicit(tmp_path: Path) -> None:
    root = tmp_path / "data/landclim/raw"
    root.mkdir(parents=True)
    (root / "landclim_ii_taxa_pft_ppe_fsp_values.csv").write_text(
        HEADER + "Open land (OL),GL,Herbs,,Poaceae,0.035,1 (0)\n"
    )
    with ZipFile(root / "landclim_ii_reveals_results.zip", "w") as archive:
        archive.writestr(
            "means/TW1.csv",
            "LCGRID_ID,Poaceae,GL,EXTRA,OL\n1,100,50,50,100\n2,NA,NA,NA,NA\n",
        )
    result = audit_landclim(EvidenceReader(tmp_path))
    member = result["archive_members"][0]
    assert member["pft_columns_without_taxonomy_definition"] == ["EXTRA"]
    assert member["rows_with_lct_sum_near_100"] == 1
    assert member["rows_with_lct_sum_near_one"] == 0
    assert member["nonnumeric_lct_row_count"] == 1
    assert (
        result["semantic_confirmation"]
        == "requires_publication_mapping_and_units_review"
    )


def test_taxonomy_separate_headings_change_owner_before_taxon() -> None:
    rows = parse_taxonomy(
        HEADER
        + "Open land (OL),GL,Herbs,,Poaceae,0.035,1 (0)\n"
        + "Forest (ST),,,,,,\n"
        + ",TBS,Trees,,,,\n"
        + ",,,,Betula,0.024,5.106 (0.303)\n"
    )
    assert rows[1]["source_lct"] == "Forest (ST)"
    assert rows[1]["lct_heading_row"] == 3
    assert rows[1]["source_pft"] == "TBS"
    assert rows[1]["pft_heading_row"] == 4
    with pytest.raises(ValueError, match="no explicit preceding group"):
        parse_taxonomy(
            HEADER
            + "Open land (OL),GL,Herbs,,Poaceae,0.035,1 (0)\n"
            + "Forest (ST),,,,Betula,0.024,5.106 (0.303)\n"
        )


def _archive_inputs(tmp_path: Path) -> Path:
    raw = tmp_path / "data/landclim/raw"
    raw.mkdir(parents=True)
    (raw / "landclim_ii_taxa_pft_ppe_fsp_values.csv").write_text(
        HEADER + "Open land (OL),GL,Herbs,,Poaceae,0.035,1 (0)\n"
    )
    return raw / "landclim_ii_reveals_results.zip"


@pytest.mark.parametrize("sums", [(1, 2), (2, 1)])
def test_duplicate_member_names_refuse_both_orders(
    tmp_path: Path, sums: tuple[int, int]
) -> None:
    with ZipFile(_archive_inputs(tmp_path), "w") as archive:
        archive.writestr("means/TW1.csv", f"LCGRID_ID,GL,OL\n1,0,{sums[0]}\n")
        with pytest.warns(UserWarning, match="Duplicate name"):
            archive.writestr("means/TW1.csv", f"LCGRID_ID,GL,OL\n1,0,{sums[1]}\n")
    with pytest.raises(ValueError, match="duplicate member names"):
        audit_landclim(EvidenceReader(tmp_path))


@pytest.mark.parametrize(
    ("table", "error"),
    [
        ("LCGRID_ID,GL,OL,OL\n1,0,0,9\n", "unique column headers"),
        ("LCGRID_ID,GL,GL,OL\n1,0,0,9\n", "unique column headers"),
        ("LCGRID_ID,GL,OL\n1,0\n", "header width"),
        ("LCGRID_ID,GL,OL\n1,0,0,9\n", "header width"),
    ],
)
def test_ambiguous_headers_and_width_are_refused(
    tmp_path: Path, table: str, error: str
) -> None:
    with ZipFile(_archive_inputs(tmp_path), "w") as archive:
        archive.writestr("means/TW1.csv", table)
    with pytest.raises(ValueError, match=error):
        audit_landclim(EvidenceReader(tmp_path))


@pytest.mark.parametrize("fields", ["NEW,GL", "NEW,OTHER"])
def test_unknown_groups_are_accounted_for_without_a_recognized_anchor(
    tmp_path: Path, fields: str
) -> None:
    with ZipFile(_archive_inputs(tmp_path), "w") as archive:
        archive.writestr("means/TW1.csv", f"LCGRID_ID,Poaceae,OL,{fields}\n1,0,0,0,0\n")
    member = audit_landclim(EvidenceReader(tmp_path))["archive_members"][0]
    assert member["output_pft_columns"] == fields.split(",")
    assert member["pft_columns_without_taxonomy_definition"] == [
        value for value in fields.split(",") if value != "GL"
    ]
    assert member["lct_sum_min"] == member["lct_sum_max"] == 0
    assert member["numeric_lct_sum_row_count"] == 1


def test_retained_pangaea_taxon_panel_and_ists_discrepancy() -> None:
    result = audit_landclim(EvidenceReader(Path(__file__).resolve().parents[4]))
    assert result["taxon_row_count"] == 31
    assert len(result["archive_members"]) == 50
    assert all(
        member["pft_columns_without_taxonomy_definition"] == ["ISTS"]
        for member in result["archive_members"]
    )
