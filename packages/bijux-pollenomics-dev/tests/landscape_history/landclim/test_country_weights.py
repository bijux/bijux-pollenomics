"""Check spherical represented-area sensitivity for Swedish source grids."""

import math
import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.country_weights import (
    represented_cell_areas,
)

pytest.importorskip("shapely", reason="landscape-geometry optional extra not installed")


def _repository() -> Path:
    return Path(
        os.environ.get("BIJUX_LANDCLIM_REPOSITORY", Path(__file__).resolve().parents[5])
    )


def _boundary(geometry: dict[str, object]) -> dict[str, object]:
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"country": "Sweden"},
                "geometry": geometry,
            }
        ],
    }


def _rectangle(
    west: float, south: float, east: float, north: float
) -> list[list[float]]:
    return [[west, south], [east, south], [east, north], [west, north], [west, south]]


def test_rectangles_partition_and_known_spherical_area() -> None:
    """Full and half cells agree with the area formula for parallels."""
    boundary = _boundary({"type": "Polygon", "coordinates": [_rectangle(0, 55, 1, 56)]})
    result = represented_cell_areas(
        boundary, {"full": (0.5, 55.5), "half": (1.0, 55.5)}
    )
    expected = (
        6371008.8**2
        * math.radians(1)
        * (math.sin(math.radians(56)) - math.sin(math.radians(55)))
    )
    assert result["full"]["represented_m2"] == pytest.approx(expected, rel=2e-7)
    assert result["full"]["fraction"] == pytest.approx(1, abs=1e-12)
    assert result["half"]["fraction"] == pytest.approx(0.5, abs=2e-7)


def test_holes_and_disconnected_parts_remain_excluded() -> None:
    """Do not fill a lake-like hole or discard a disconnected polygon."""
    boundary = _boundary(
        {
            "type": "MultiPolygon",
            "coordinates": [
                [_rectangle(0, 55, 0.5, 56), _rectangle(0.1, 55.1, 0.2, 55.2)],
                [_rectangle(0.75, 55, 1, 56)],
            ],
        }
    )
    result = represented_cell_areas(boundary, {"cell": (0.5, 55.5)})
    assert 0.73 < result["cell"]["fraction"] < 0.75


def test_refuses_invalid_empty_and_unknown_boundary() -> None:
    """Invalid and unsupported geometry never becomes a zero area weight."""
    invalid = _boundary(
        {
            "type": "Polygon",
            "coordinates": [[[0, 55], [1, 56], [1, 55], [0, 56], [0, 55]]],
        }
    )
    with pytest.raises(ValueError, match="[Ii]nvalid"):
        represented_cell_areas(invalid, {"a": (0.5, 55.5)})
    outside = _boundary({"type": "Polygon", "coordinates": [_rectangle(0, 55, 1, 56)]})
    with pytest.raises(ValueError, match="[Ee]mpty"):
        represented_cell_areas(outside, {"a": (10.5, 55.5)})
    with pytest.raises(ValueError, match="Sweden"):
        represented_cell_areas(
            {"type": "FeatureCollection", "features": []}, {"a": (0.5, 55.5)}
        )


def test_real_country_weights_match_separate_equal_area_projection() -> None:
    """Cross-check all 26 retained cells in a spherical equal-area projection."""
    from importlib import import_module
    import json

    import pyproj

    shapely = import_module("shapely")
    geometry = import_module("shapely.geometry")
    transform = import_module("shapely.ops").transform

    from bijux_pollenomics_dev.landscape_history.landclim.inputs import load_cells
    from bijux_pollenomics_dev.landscape_history.landclim.paired_sensitivity import (
        diagnostic,
    )

    root = _repository()
    result = diagnostic(root, cereal_components=True, country_weights=True)
    whole, country = result["bands"], result["country_weighted"]
    assert result["schema_version"] == "swedish-landclim-paired-sensitivity.v3"
    assert len(country["cell_areas"]) == 26
    assert len(country["bands"]) == len(whole) == 15
    boundary = json.loads(
        (
            root / "data/boundaries/normalized/nordic_country_boundaries.geojson"
        ).read_bytes()
    )
    sweden = geometry.shape(
        next(f for f in boundary["features"] if f["properties"]["country"] == "Sweden")[
            "geometry"
        ]
    )
    radius = 6371008.8
    geographic = pyproj.CRS.from_proj4(f"+proj=longlat +R={radius} +no_defs")
    projected = pyproj.CRS.from_proj4(
        f"+proj=laea +lat_0=60 +lon_0=15 +R={radius} +units=m +no_defs"
    )
    project = pyproj.Transformer.from_crs(
        geographic, projected, always_xy=True
    ).transform
    boundary_projected = transform(project, shapely.segmentize(sweden, 0.005))
    cells = {c.grid_id: c for c in load_cells(root)}
    for grid, entry in country["cell_areas"].items():
        cell = cells[grid]
        rectangle = geometry.box(
            cell.longitude - 0.5,
            cell.latitude - 0.5,
            cell.longitude + 0.5,
            cell.latitude + 0.5,
        )
        projected_rectangle = transform(project, shapely.segmentize(rectangle, 0.005))
        alternative = boundary_projected.intersection(projected_rectangle).area
        assert entry["represented_m2"] == pytest.approx(alternative, rel=2e-7, abs=2.0)
        assert 0 < entry["fraction"] <= 1 + 1e-8
    for baseline, weighted in zip(whole, country["bands"], strict=True):
        for key in (
            "band_count",
            "band_index",
            "matched_grid_ids",
            "fixed_recent_grid_ids",
            "fixed_recent_status",
            "older_available_grid_ids",
            "younger_available_grid_ids",
        ):
            assert weighted[key] == baseline[key]
    indexed = {(c.grid_id, c.younger_bp, c.older_bp): c for c in load_cells(root)}
    for weighted in country["bands"]:
        grids = weighted["matched_grid_ids"]
        for name, native in (
            ("source_OL", "OL"),
            ("rye", "Secale"),
            ("other_cereals", "Cerealia.t"),
        ):
            for field, cohort, window in (
                (
                    "available_older_mean",
                    weighted["older_available_grid_ids"],
                    (100, 350),
                ),
                (
                    "available_younger_mean",
                    weighted["younger_available_grid_ids"],
                    (0, 100),
                ),
                (
                    "fixed_recent_older_mean",
                    weighted["fixed_recent_grid_ids"],
                    (100, 350),
                ),
                (
                    "fixed_recent_younger_mean",
                    weighted["fixed_recent_grid_ids"],
                    (0, 100),
                ),
            ):
                if not cohort:
                    assert weighted["metrics"][name][field] is None
                    continue
                cohort_weights = [
                    country["cell_areas"][grid]["represented_m2"] for grid in cohort
                ]
                values = [indexed[grid, *window].estimates[native] for grid in cohort]
                expected_mean = math.fsum(
                    w * v for w, v in zip(cohort_weights, values, strict=True)
                ) / math.fsum(cohort_weights)
                assert weighted["metrics"][name][field] == pytest.approx(
                    expected_mean, abs=1e-10
                )
            if not grids:
                assert weighted["metrics"][name]["matched_change_pp"] is None
                continue
            weights = [country["cell_areas"][grid]["represented_m2"] for grid in grids]
            changes = [
                indexed[grid, 0, 100].estimates[native]
                - indexed[grid, 100, 350].estimates[native]
                for grid in grids
            ]
            expected = math.fsum(
                w * d for w, d in zip(weights, changes, strict=True)
            ) / math.fsum(weights)
            assert weighted["metrics"][name]["matched_change_pp"] == pytest.approx(
                expected, abs=1e-10
            )
            if len(grids) > 1:
                for i, grid in enumerate(grids):
                    remaining = [j for j in range(len(grids)) if j != i]
                    expected_loo = math.fsum(
                        weights[j] * changes[j] for j in remaining
                    ) / math.fsum(weights[j] for j in remaining)
                    assert weighted["metrics"][name]["leave_one_out_change_pp"][
                        grid
                    ] == pytest.approx(expected_loo, abs=1e-10)
            else:
                assert weighted["metrics"][name]["leave_one_out_change_pp"] == {}
    for grid in cells:
        assert country["cell_areas"][grid]["represented_m2"] <= country["cell_areas"][
            grid
        ]["whole_m2"] * (1 + 1e-8)
    south = next(
        b for b in country["bands"] if b["band_count"] == 5 and b["band_index"] == 0
    )
    assert south["metrics"]["source_OL"]["matched_change_pp"] == pytest.approx(
        -11.944473, abs=1e-5
    )
    assert south["metrics"]["rye"]["matched_change_pp"] == pytest.approx(
        -3.795577, abs=1e-5
    )
    north = next(
        b for b in country["bands"] if b["band_count"] == 5 and b["band_index"] == 3
    )
    assert north["fixed_recent_status"] == "unavailable"
    assert north["metrics"]["rye"]["fixed_recent_older_mean"] is None


def test_country_pin_drift_refuses_before_geometry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A changed country-boundary identity cannot silently alter support."""

    from bijux_pollenomics_dev.landscape_history.landclim import paired_sensitivity

    root = _repository()
    path = next(iter(paired_sensitivity.COUNTRY_PINS))
    monkeypatch.setitem(paired_sensitivity.COUNTRY_PINS, path, "changed")
    with pytest.raises(ValueError, match="boundary identity changed"):
        paired_sensitivity.diagnostic(root, country_weights=True)


def test_area_ignores_only_zero_area_boundary_touches() -> None:
    """A polygon with an edge-only touch does not add represented area."""
    boundary = _boundary(
        {
            "type": "MultiPolygon",
            "coordinates": [
                [_rectangle(0, 55, 0.5, 56)],
                [_rectangle(1, 55, 2, 56)],
            ],
        }
    )
    result = represented_cell_areas(boundary, {"cell": (0.5, 55.5)})
    assert result["cell"]["fraction"] == pytest.approx(0.5, abs=2e-7)


def test_out_of_range_coordinates_refused() -> None:
    """Projected coordinates cannot be silently interpreted as lon/lat."""
    boundary = _boundary(
        {"type": "Polygon", "coordinates": [_rectangle(0, 555, 1, 556)]}
    )
    with pytest.raises(ValueError, match="coordinates"):
        represented_cell_areas(boundary, {"cell": (0.5, 55.5)})


@pytest.mark.parametrize("drift", ["longitude", "latitude", "duplicate"])
def test_country_mode_refuses_inconsistent_grid_identity(
    monkeypatch: pytest.MonkeyPatch, drift: str
) -> None:
    """One grid cannot silently change position or repeat a window."""
    from dataclasses import replace

    from bijux_pollenomics_dev.landscape_history.landclim import paired_sensitivity
    from bijux_pollenomics_dev.landscape_history.landclim.inputs import load_cells

    root = _repository()
    original = load_cells(root)
    changed = list(original)
    selected = next(
        i
        for i, cell in enumerate(changed)
        if cell.grid_id == "832" and cell.younger_bp == 0
    )
    if drift == "duplicate":
        changed.append(changed[selected])
        message = "duplicate study cell while checking published source"
    else:
        value = getattr(changed[selected], drift)
        changed[selected] = replace(changed[selected], **{drift: value + 0.01})
        message = "published source location or quality differs"
    monkeypatch.setattr(paired_sensitivity, "load_cells", lambda _: tuple(changed))
    with pytest.raises(ValueError, match=message):
        paired_sensitivity.diagnostic(root, country_weights=True)


def test_repository_default_does_not_require_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Ordinary test execution uses the checkout containing this file."""
    monkeypatch.delenv("BIJUX_LANDCLIM_REPOSITORY", raising=False)
    assert _repository() == Path(__file__).resolve().parents[5]
