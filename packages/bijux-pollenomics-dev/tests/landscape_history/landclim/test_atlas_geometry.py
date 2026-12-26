"""Round-trip the source-qualified, separately identified atlas geometry."""

import json
from pathlib import Path

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.atlas_geometry import layers
from bijux_pollenomics_dev.landscape_history.landclim.atlas_sources import source_frames


def test_grid_and_site_layers_keep_native_support_and_refusals() -> None:
    root = Path(__file__).resolve().parents[5]
    result = layers(root, source_frames(root))
    grids = result["grids"]["features"]
    assert len(grids) == 26
    far_north = next(row for row in grids if row["id"] == "1436")
    assert far_north["geometry"]["coordinates"] == [
        [[20, 68], [21, 68], [21, 69], [20, 69], [20, 68]]
    ]
    recent = far_north["properties"]["windows"][0]
    assert (recent["younger_bp"], recent["older_bp"]) == (0, 100)
    assert recent["status"] == "eligible" and recent["cereals"] == 0
    gap = next(row for row in grids if row["id"] == "1336")
    invalid = next(
        row for row in gap["properties"]["windows"] if row["younger_bp"] == 350
    )
    assert invalid["status"] == "invalid" and invalid["open_land"] is None
    site = result["sites"]["features"][0]
    assert site["id"] == "937075:KAS"
    assert site["geometry"]["coordinates"] == [20.016667, 63.916667]
    assert site["properties"]["local_estimate"] == "unavailable"
    assert "open_land" not in site["properties"]
    paired = result["sites"]["features"][1]
    assert paired["id"] == "937075:BOKE"
    lon, lat = paired["geometry"]["coordinates"]
    grid = next(row for row in grids if row["id"] == "779")
    ring = grid["geometry"]["coordinates"][0]
    assert ring[0][0] < lon < ring[2][0] and ring[0][1] < lat < ring[2][1]
    assert paired["properties"]["local_estimate"] == "unavailable"
    assert "open_land" not in paired["properties"]
    pollen = result["sites"]["features"][2]
    assert pollen["id"] == "neotoma:28872:39241:54001"
    assert pollen["geometry"]["coordinates"] == [13.4375, 55.57556]
    assert pollen["properties"]["cross_provider_link"] == "unresolved"
    assert "pollen" not in paired["properties"]


def test_geojson_round_trips_through_independent_geometry_library() -> None:
    shapely = pytest.importorskip("shapely")
    root = Path(__file__).resolve().parents[5]
    result = layers(root, source_frames(root))
    for collection in result.values():
        for feature in collection["features"]:
            geometry = shapely.from_geojson(json.dumps(feature["geometry"]))
            restored = json.loads(shapely.to_geojson(geometry))
            assert restored == feature["geometry"]
            # Geometry conversion must not rewrite evidence identity or status.
            round_trip = json.loads(json.dumps({**feature, "geometry": restored}))
            assert round_trip == feature
    unresolved = {
        "type": "Feature",
        "id": "unresolved",
        "geometry": None,
        "properties": {"status": "unavailable"},
    }
    assert json.loads(json.dumps(unresolved))["geometry"] is None
