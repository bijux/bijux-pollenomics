"""The selected LandClim study must reject impossible source-cell geography."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.inputs import SOURCE, load_cells


@pytest.fixture
def source() -> tuple[Path, dict[str, Any]]:
    repository = Path(
        os.environ.get("BIJUX_TEST_REPOSITORY", Path(__file__).resolve().parents[5])
    )
    path = repository / SOURCE
    if not path.is_file():
        pytest.skip("retained modeled grid input is unavailable")
    payload = json.loads(path.read_text())
    payload["features"] = [
        feature
        for feature in payload["features"]
        if feature["properties"].get("dataset_id") == "937075"
        and feature["properties"].get("country") == "Sweden"
    ]
    return repository, payload


@pytest.mark.parametrize(
    ("longitude", "latitude", "valid"),
    [
        (-181.0, None, False),
        (180.0, None, False),
        (500.0, None, False),
        (10.0, -90.5, False),
        (10.0, 90.0, False),
        (-180.0, None, True),
        (179.0, None, True),
    ],
)
def test_grid_longitudes_stay_within_geographic_bounds(
    source: tuple[Path, dict[str, Any]],
    monkeypatch: pytest.MonkeyPatch,
    longitude: float,
    latitude: float | None,
    valid: bool,
) -> None:
    repository, payload = source
    features = payload["features"]
    grid_id = features[0]["properties"]["parent_grid_record_id"]
    for feature in features:
        if feature["properties"]["parent_grid_record_id"] == grid_id:
            y = (
                feature["geometry"]["coordinates"][0][0][1]
                if latitude is None
                else latitude
            )
            feature["geometry"]["coordinates"][0] = [
                [longitude, y],
                [longitude + 1, y],
                [longitude + 1, y + 1],
                [longitude, y + 1],
                [longitude, y],
            ]
    raw = json.dumps(payload)
    original = Path.read_text

    def selected(path: Path, *args: Any, **kwargs: Any) -> str:
        return raw if path == repository / SOURCE else original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", selected)
    if not valid:
        with pytest.raises(ValueError, match="geometry"):
            load_cells(repository)
        return
    rows = load_cells(repository)
    assert len(rows) == 650
    assert all(
        c.longitude == longitude + 0.5 for c in rows if c.grid_id == str(grid_id)
    )


@pytest.mark.parametrize(
    "damage",
    [
        "boolean_first",
        "boolean_other",
        "nonfinite",
        "infinite",
        "oversized_int",
        "string",
        "short_vertex",
        "long_vertex",
        "missing_ring",
    ],
)
def test_malformed_vertex_shapes_and_values_are_refused(
    source: tuple[Path, dict[str, Any]], monkeypatch: pytest.MonkeyPatch, damage: str
) -> None:
    repository, payload = source
    feature = payload["features"][0]
    y = feature["geometry"]["coordinates"][0][0][1]
    ring: list[list[Any]] = [[1, y], [2.0, y], [2, y + 1], [1.0, y + 1], [1, y]]
    if damage == "boolean_first":
        ring[0][0] = True
    elif damage == "boolean_other":
        ring[3][0] = True
    elif damage == "nonfinite":
        ring[2][0] = float("nan")
    elif damage == "infinite":
        ring[2][0] = float("inf")
    elif damage == "oversized_int":
        ring[2][0] = 10**400
    elif damage == "string":
        ring[2][0] = "2"
    elif damage == "short_vertex":
        ring[0] = [1]
    elif damage == "long_vertex":
        ring[3].append(7)
    feature["geometry"]["coordinates"] = [] if damage == "missing_ring" else [ring]
    raw = json.dumps(payload)
    original = Path.read_text

    def selected(path: Path, *args: Any, **kwargs: Any) -> str:
        return raw if path == repository / SOURCE else original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", selected)
    with pytest.raises(ValueError, match="geometry"):
        load_cells(repository)


def test_mixed_integer_and_float_vertices_remain_valid(
    source: tuple[Path, dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    repository, payload = source
    grid_id = payload["features"][0]["properties"]["parent_grid_record_id"]
    for feature in payload["features"]:
        if feature["properties"]["parent_grid_record_id"] == grid_id:
            y = int(feature["geometry"]["coordinates"][0][0][1])
            feature["geometry"]["coordinates"][0] = [
                [10, y],
                [11.0, y],
                [11, float(y + 1)],
                [10.0, y + 1],
                [10, y],
            ]
    raw = json.dumps(payload)
    original = Path.read_text

    def selected(path: Path, *args: Any, **kwargs: Any) -> str:
        return raw if path == repository / SOURCE else original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", selected)
    cells = load_cells(repository)
    assert (
        sum(cell.grid_id == str(grid_id) and cell.longitude == 10.5 for cell in cells)
        == 25
    )
