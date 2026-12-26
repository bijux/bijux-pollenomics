"""Reproduce coverage and matched-cohort captions from retained source values."""

from copy import deepcopy
from decimal import Decimal
from pathlib import Path

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.atlas_captions import captions
from bijux_pollenomics_dev.landscape_history.landclim.atlas_sources import source_frames


def test_legacy_coverage_and_five_band_changes() -> None:
    frames = source_frames(Path(__file__).resolve().parents[5])
    result = captions(frames)
    assert result["holdout"] == {
        "site_count": 3,
        "sample_count": 228,
        "attempted_site_bins": 54,
        "scored_site_bins": 51,
        "refused_site_bins": 3,
        "unscored_site_bins": 0,
    }
    bands = result["landscape"]["bands"]
    assert len(bands) == 5
    assert bands[0]["grid_count"] == 8
    assert Decimal(bands[0]["open_land_change_pp"]) == pytest.approx(
        Decimal("-11.315657021294161"), abs=Decimal("1e-11")
    )
    assert Decimal(bands[0]["cereal_change_pp"]) == pytest.approx(
        Decimal("-3.117853121134901"), abs=Decimal("1e-11")
    )
    assert (
        bands[3]["status"] == "unavailable" and bands[3]["open_land_change_pp"] is None
    )
    assert Decimal(bands[4]["open_land_change_pp"]) > 0


def test_changed_cohort_refuses_stale_caption() -> None:
    frames = deepcopy(source_frames(Path(__file__).resolve().parents[5]))
    row = next(
        row
        for row in frames["components"]
        if row["comparison"] == "cell" and row["grid_ids"] == "779"
    )
    row["younger_ol_percent"] = "0"
    with pytest.raises(ValueError, match="disagrees with source cells"):
        captions(frames)


def test_high_quality_cohort_recomputes_five_bands_from_source_cells() -> None:
    frames = source_frames(Path(__file__).resolve().parents[5])
    fixed = captions(frames)["landscape"]["bands"]
    high = captions(frames, "both_high")["landscape"]["bands"]
    assert [row["grid_count"] for row in fixed] == [8, 5, 4, 0, 4]
    assert [row["grid_count"] for row in high] == [8, 2, 0, 0, 1]
    assert Decimal(high[1]["open_land_change_pp"]) == pytest.approx(
        Decimal("-13.260297381241486"), abs=Decimal("1e-11")
    )
    assert high[2]["status"] == "unavailable"
