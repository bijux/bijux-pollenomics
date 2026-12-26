"""Represent admitted site and grid geometry without inventing lake shapes."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .atlas_sources import _read_locked
from .inputs import SOURCE, load_cells


def _window_order(row: dict[str, Any]) -> int:
    return int(row["younger_bp"])


def layers(repository: Path, frames: dict[str, Any]) -> dict[str, Any]:
    """Retain native grid polygons and a distinct source-metadata site point.

    The grid loader validates the source's exact one-degree polygon geometry.
    A reported lake site is not evidence of a separately identified lake polygon.
    """
    root = repository.resolve()
    _read_locked(root, SOURCE, frames["sources"][SOURCE])
    native = load_cells(root)
    _read_locked(root, SOURCE, frames["sources"][SOURCE])
    by_key = {
        (row["grid_id"], int(row["younger_bp"]), int(row["older_bp"])): row
        for row in frames["grid_rows"]
    }
    if len(by_key) != len(native):
        raise ValueError("Grid geometry and value frames have different support")
    locations: dict[str, tuple[float, float]] = {}
    grouped: dict[str, list[dict[str, Any]]] = {}
    for cell in native:
        row = by_key[(cell.grid_id, cell.younger_bp, cell.older_bp)]
        if (
            (cell.longitude, cell.latitude)
            != (float(row["longitude"]), float(row["latitude"]))
            or cell.status != row["status"]
            or cell.quality != row["quality"]
        ):
            raise ValueError("Native geometry disagrees with retained cell history")
        location = (cell.longitude, cell.latitude)
        if cell.grid_id in locations and locations[cell.grid_id] != location:
            raise ValueError("Grid geometry changes between windows")
        locations[cell.grid_id] = location
        grouped.setdefault(cell.grid_id, []).append(
            {
                "younger_bp": cell.younger_bp,
                "older_bp": cell.older_bp,
                "status": row["status"],
                "reason": row["reason"],
                "quality": row["quality"],
                "open_land": None
                if row["source_OL"] == ""
                else float(row["source_OL"]),
                "cereals": None if row["source_AL"] == "" else float(row["source_AL"]),
            }
        )
    features: list[dict[str, Any]] = []
    for grid, (lon, lat) in sorted(locations.items()):
        x, y = lon - 0.5, lat - 0.5
        features.append(
            {
                "type": "Feature",
                "id": grid,
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [
                        [[x, y], [x + 1, y], [x + 1, y + 1], [x, y + 1], [x, y]]
                    ],
                },
                "properties": {
                    "source": "PANGAEA 937075",
                    "unit": "percentage_cover",
                    "age_unit": "years BP relative to 1950",
                    "windows": sorted(grouped[grid], key=_window_order),
                },
            }
        )
    points = []
    for site in (frames["site"], frames["paired_site"]):
        points.append(
            {
                "type": "Feature",
                "id": site["id"],
                "geometry": {
                    "type": "Point",
                    "coordinates": [site["longitude"], site["latitude"]],
                },
                "properties": {
                    "name": site["name"],
                    "source": "PANGAEA 937075 metadata workbook",
                    "source_grid_label": site["source_grid_label"],
                    "source_sample_count": site["source_sample_count"],
                    "source_window_count": site["source_window_count"],
                    "local_estimate": "unavailable",
                    "dossier": "unavailable",
                },
            }
        )
    source_site = frames["pollen_site"]
    points.append(
        {
            "type": "Feature",
            "id": source_site["id"],
            "geometry": {
                "type": "Point",
                "coordinates": [source_site["longitude"], source_site["latitude"]],
            },
            "properties": {
                "name": source_site["name"],
                "source": "Neotoma EPD site 28872, collection 39241, dataset 54001",
                "source_sample_count": source_site["source_sample_count"],
                "source_window_count": None,
                "local_estimate": "unavailable",
                "dossier": "unavailable",
                "cross_provider_link": "unresolved",
            },
        }
    )
    return {
        "grids": {"type": "FeatureCollection", "features": features},
        "sites": {"type": "FeatureCollection", "features": points},
    }
