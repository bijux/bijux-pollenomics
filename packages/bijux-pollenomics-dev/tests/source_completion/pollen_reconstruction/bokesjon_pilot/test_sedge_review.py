"""Source-bound sedge and family rows remain distinct in the pilot."""

from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
    sample_contributions,
)


def test_native_sedge_review_exposes_same_owner_family_rows() -> None:
    repository = Path(__file__).resolve().parents[6]
    result = sample_contributions.read_sedge_review(repository)
    assert result["reported_pollen_nisp"] == 3973
    assert result["reported_cereal_nisp"] == 30
    assert result["reported_sedge_nisp"] == 3
    assert result["terrestrial_denominator"] is None
    assert [row["sample_id"] for row in result["samples"]] == [
        233252,
        233253,
        233254,
        233255,
    ]
    assert [row["family"]["count"] for row in result["samples"]] == [31, 41, 39, 29]
    assert [row["sedge"]["count"] for row in result["samples"]] == [2, None, 1, None]
    assert [
        row["sedge"]["state"].startswith("omitted_") for row in result["samples"]
    ] == [False, True, False, True]
    assert [row["cereal_undifferentiated"]["count"] for row in result["samples"]] == [
        None,
        1,
        None,
        2,
    ]
    assert [row["cereal_type"]["count"] for row in result["samples"]] == [4, 6, 11, 6]
    assert all(
        row["selected_age"]["ageyounger"] < 2700
        and row["selected_age"]["ageolder"] >= 3200
        for row in result["samples"]
    )
    assert result["dataset_id"] == 23013


def test_changed_taxon_definition_is_refused(tmp_path: Path) -> None:
    """Reject a changed leaf before interpreting any count rows."""
    repository = Path(__file__).resolve().parents[6]
    protocol = tmp_path / sample_contributions.PROTOCOL
    protocol.parent.mkdir(parents=True)
    protocol.symlink_to(repository / sample_contributions.PROTOCOL)
    source = tmp_path / "data/neotoma/raw/bokesjon-core-sources/taxon-definitions"
    source.mkdir(parents=True)
    (source / "taxon-33953.json").write_text("{}")
    with pytest.raises(ValueError, match="Taxon definition identity differs"):
        sample_contributions.read_sedge_review(tmp_path)


def test_changed_native_source_is_refused(tmp_path: Path) -> None:
    """A changed public source cannot supply selected counts."""
    repository = Path(__file__).resolve().parents[6]
    protocol = tmp_path / sample_contributions.PROTOCOL
    protocol.parent.mkdir(parents=True)
    protocol.symlink_to(repository / sample_contributions.PROTOCOL)
    relative = Path("data/neotoma/raw/bokesjon-core-sources/taxon-definitions")
    (tmp_path / relative).parent.mkdir(parents=True)
    (tmp_path / relative).symlink_to(repository / relative, target_is_directory=True)
    source = (
        tmp_path / "data/neotoma/raw/neotoma_pollen_dataset_downloads/part-005.json"
    )
    source.parent.mkdir(parents=True)
    source.write_bytes(b"changed")
    with pytest.raises(ValueError, match="Source identity differs"):
        sample_contributions.read_sedge_review(tmp_path)


def test_changed_pilot_protocol_is_refused(tmp_path: Path) -> None:
    """Reject a different selected-window protocol."""
    protocol = tmp_path / sample_contributions.PROTOCOL
    protocol.parent.mkdir(parents=True)
    protocol.write_text("{}")
    with pytest.raises(ValueError, match="protocol identity differs"):
        sample_contributions.read_sedge_review(tmp_path)


def test_cereal_overlap_bounds_preserve_omissions_in_actual_reader() -> None:
    """Report overlap bounds without turning an omitted category into zero."""
    repository = Path(__file__).resolve().parents[6]
    result = sample_contributions.read_sedge_review(repository)
    assert [row["cereal_union_bounds"] for row in result["samples"]] == [
        {"lower": 4, "upper": None},
        {"lower": 6, "upper": 7},
        {"lower": 11, "upper": None},
        {"lower": 6, "upper": 8},
    ]
    assert result["cereal_union_bounds"] == {"lower": 27, "upper": None}
    assert result["cereal_ppe_excluded_unique_grains"] is None
    assert result["reported_cereal_nisp"] == 30
    assert result["reported_sedge_nisp"] == 3


@pytest.mark.parametrize(
    ("first", "second", "expected"),
    [
        (5, 4, {"lower": 5, "upper": 9}),
        (0, 4, {"lower": 4, "upper": 4}),
        (None, 4, {"lower": 4, "upper": None}),
        (None, None, {"lower": None, "upper": None}),
    ],
)
def test_cereal_overlap_bounds_distinguish_missing_and_zero(
    first: int | None, second: int | None, expected: dict[str, int | None]
) -> None:
    """The result permits overlap without inventing an unreported count."""
    assert sample_contributions._cereal_union_bounds(first, second) == expected
