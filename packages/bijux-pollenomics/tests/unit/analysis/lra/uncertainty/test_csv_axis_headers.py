"""Ambiguous historical axis labels cannot identify a taxon and a ring."""

from pathlib import Path

import pytest

from bijux_pollenomics.analysis.lra.uncertainty import ordered_statistics
from bijux_pollenomics.analysis.lra.uncertainty.csv_tables import read_child_rows
from bijux_pollenomics_lra.api import LoveConfig, run_love
from bijux_pollenomics_lra.resources.examples import load_love_example


def test_legacy_reader_refuses_duplicate_index_header(tmp_path: Path) -> None:
    table = tmp_path / "cover.csv"
    table.write_text("index,index\n1,0.2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Ambiguous child table columns"):
        read_child_rows(table)


def test_ordered_reader_refuses_duplicate_ring_header(tmp_path: Path) -> None:
    table = tmp_path / "cover.csv"
    table.write_text("ring_id,ring_id\nring_1,0.2\n", encoding="utf-8")
    with pytest.raises(ordered_statistics.ChildStructureError, match="columns differ"):
        ordered_statistics._table(table, ["ring_id", "ring_id"])


@pytest.mark.parametrize("profile", ["legacy-radius-v1", "ordered-ring-id-v1"])
def test_real_love_output_round_trips_through_profile_reader(
    profile: str, tmp_path: Path
) -> None:
    local, regional, data, rings = load_love_example()
    config = LoveConfig(
        "analytical",
        "lake",
        300,
        12.9,
        2,
        repeats=2,
        stochastic=False,
        ring_identity_profile=profile,
    )
    result = run_love(local, regional, data["ppes"], rings.iloc[8:10], config)
    table = result.write(tmp_path / "love") / "cover_mean.csv"
    if profile == "ordered-ring-id-v1":
        rows = ordered_statistics._table(
            table, ["ring_id", *result.cover["mean"].columns]
        )
        assert [row["ring_id"] for row in rows] == result.cover["mean"].index.tolist()
    else:
        rows = read_child_rows(table)
        assert [float(row["index"]) for row in rows] == result.cover[
            "mean"
        ].index.tolist()
    for row, (_, expected) in zip(rows, result.cover["mean"].iterrows(), strict=True):
        for taxon, value in expected.items():
            assert float(row[taxon]) == pytest.approx(value, nan_ok=True)
