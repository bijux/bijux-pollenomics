"""Round-trip retained atlas features through an independent GIS driver."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

fiona = pytest.importorskip("fiona", reason="Fiona GIS driver is optional")


def test_emitted_layers_survive_gis_roundtrip_with_declared_id_loss() -> None:
    root = Path(__file__).resolve().parents[5]
    atlas = root / "reports/science/swedish-landscape-history/atlas"
    (root / "artifacts").mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="atlas-gis-", dir=root / "artifacts") as parent:
        for kind in ("grids", "sites"):
            original = json.loads((atlas / f"{kind}.geojson").read_bytes())
            output = Path(parent) / f"{kind}.geojson"
            with fiona.open(atlas / f"{kind}.geojson") as source:
                assert source.crs.to_epsg() == 4326
                with fiona.open(
                    output,
                    "w",
                    driver="GeoJSON",
                    crs=source.crs,
                    schema=source.schema,
                    encoding="UTF-8",
                ) as sink:
                    for feature in source:
                        sink.write(feature)
            with fiona.open(output) as restored:
                assert restored.crs.to_epsg() == 4326
            rebuilt = json.loads(output.read_bytes())
            by_id = {row["properties"]["id"]: row for row in rebuilt["features"]}
            assert len(by_id) == len(original["features"])
            for row in original["features"]:
                converted = by_id[row["id"]]
                # GDAL stores the original top-level ID as the 'id' property.
                assert "id" not in converted
                assert converted["geometry"] == row["geometry"]
                for key, value in row["properties"].items():
                    assert converted["properties"][key] == value
            if kind == "grids":
                north = by_id["1436"]["properties"]["windows"][0]
                assert (north["younger_bp"], north["older_bp"]) == (0, 100)
                assert north["status"] == "eligible" and north["cereals"] == 0
                invalid = next(
                    row
                    for row in by_id["1336"]["properties"]["windows"]
                    if row["younger_bp"] == 350
                )
                assert invalid["status"] == "invalid" and invalid["open_land"] is None
            else:
                native = by_id["neotoma:28872:39241:54001"]["properties"]
                assert native["source_window_count"] is None
                assert native["cross_provider_link"] == "unresolved"
        manifest = json.loads((atlas / "layer-manifest.json").read_bytes())
        assert manifest["layers"]["waterbodies"]["status"] == "unavailable"


def test_synthetic_unresolved_geometry_remains_null() -> None:
    root = Path(__file__).resolve().parents[5]
    (root / "artifacts").mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="atlas-gis-null-", dir=root / "artifacts") as parent:
        output = Path(parent) / "unresolved.geojson"
        schema = {
            "geometry": "Point",
            "properties": {"source_id": "str", "status": "str"},
        }
        with fiona.open(
            output, "w", driver="GeoJSON", crs="EPSG:4326", schema=schema
        ) as sink:
            sink.write(
                {
                    "type": "Feature",
                    "geometry": None,
                    "properties": {
                        "source_id": "unresolved-control",
                        "status": "unavailable",
                    },
                }
            )
        with fiona.open(output) as restored:
            feature = next(iter(restored))
            assert feature.geometry is None
            assert feature.properties["source_id"] == "unresolved-control"
            assert feature.properties["status"] == "unavailable"
