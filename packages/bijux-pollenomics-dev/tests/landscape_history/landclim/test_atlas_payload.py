"""Check atlas source and model evidence remain separately owned."""

from pathlib import Path

from bijux_pollenomics_dev.landscape_history.landclim.atlas_geometry import layers
from bijux_pollenomics_dev.landscape_history.landclim.atlas_payload import (
    payload,
    script_bytes,
)
from bijux_pollenomics_dev.landscape_history.landclim.atlas_sources import source_frames


def test_payload_retains_window_support_zero_and_site_denominators() -> None:
    root = Path(__file__).resolve().parents[5]
    frames = source_frames(root)
    data = payload(frames, layers(root, frames))
    assert len(data["windows"]) == 25
    assert len(data["grids"]["features"]) == 26
    assert len(data["sites"]["features"]) == 2
    assert data["pollen"] == {
        "younger": {"positive": 2, "unreported": 0},
        "older": {"positive": 4, "unreported": 1},
    }
    assert "3 sites" in data["headline"] and "51 of 54" in data["headline"]
    north = next(row for row in data["grids"]["features"] if row["id"] == "1436")
    assert north["properties"]["windows"][0]["cereals"] == 0
    assert all(
        "open_land" not in row["properties"] for row in data["sites"]["features"]
    )
    assert script_bytes(data).startswith(b"window.SWEDISH_ATLAS = {")
