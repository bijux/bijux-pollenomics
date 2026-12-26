"""Compute represented Swedish administrative area for existing grid cells.

This internal geometry helper accepts caller-supplied geometry; only the
source-bound diagnostic checks the retained input byte identities.
"""

from __future__ import annotations

from importlib import import_module
from math import fsum, isfinite
from typing import Any

EARTH_RADIUS_M = 6_371_008.8
SEGMENT_DEGREES = 0.005


def represented_cell_areas(
    boundary: dict[str, Any], centers: dict[str, tuple[float, float]]
) -> dict[str, dict[str, float]]:
    """Intersect one-degree cells with the given valid Swedish polygon.

    Edges are interpreted as straight in longitude/latitude and densified
    before measuring on the same sphere as the existing whole-cell weighting.
    Zero-dimensional intersections have zero area; empty cell support refuses.
    """
    try:
        pyproj = import_module("pyproj")
        shapely = import_module("shapely")
        geometry = import_module("shapely.geometry")
        operations = import_module("shapely.ops")
    except ImportError as error:
        raise ValueError(
            "Country weights require the optional geospatial dependencies"
        ) from error

    if boundary.get("type") != "FeatureCollection" or not isinstance(
        boundary.get("features"), list
    ):
        raise ValueError("Invalid Swedish boundary collection")
    matches = [
        item
        for item in boundary["features"]
        if isinstance(item, dict)
        and isinstance(item.get("properties"), dict)
        and item["properties"].get("country") == "Sweden"
    ]
    if len(matches) != 1:
        raise ValueError("Expected one Sweden boundary")
    try:
        polygon = geometry.shape(matches[0]["geometry"])
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("Invalid Swedish boundary geometry") from error
    if (
        polygon.geom_type not in ("Polygon", "MultiPolygon")
        or polygon.is_empty
        or not polygon.is_valid
    ):
        raise ValueError("Invalid Swedish boundary geometry")
    west, south, east, north = polygon.bounds
    if (
        not all(isfinite(v) for v in (west, south, east, north))
        or not -180 <= west <= east <= 180
        or not -90 <= south <= north <= 90
    ):
        raise ValueError("Invalid Swedish boundary coordinates")
    geod = pyproj.Geod(a=EARTH_RADIUS_M, b=EARTH_RADIUS_M)

    def area(geometry: Any) -> float:
        if geometry.is_empty:
            return 0.0
        if geometry.geom_type == "Polygon":
            dense = operations.orient(
                shapely.segmentize(geometry, SEGMENT_DEGREES), sign=1.0
            )
            return abs(float(geod.geometry_area_perimeter(dense)[0]))
        if geometry.geom_type in ("MultiPolygon", "GeometryCollection"):
            return fsum(area(part) for part in geometry.geoms)
        if geometry.geom_type in (
            "LineString",
            "MultiLineString",
            "Point",
            "MultiPoint",
        ):
            return 0.0
        raise ValueError("Unsupported boundary intersection")

    result: dict[str, dict[str, float]] = {}
    for grid, (longitude, latitude) in centers.items():
        if (
            not grid
            or not isfinite(longitude)
            or not isfinite(latitude)
            or not (-179.5 <= longitude <= 179.5 and -89.5 <= latitude <= 89.5)
        ):
            raise ValueError("Invalid source-cell center")
        cell = geometry.box(
            longitude - 0.5, latitude - 0.5, longitude + 0.5, latitude + 0.5
        )
        intersection = polygon.intersection(cell)
        if not intersection.is_valid:
            raise ValueError("Invalid boundary intersection")
        whole, represented = area(cell), area(intersection)
        if (
            not isfinite(whole)
            or not isfinite(represented)
            or whole <= 0
            or represented < 0
        ):
            raise ValueError("Invalid represented cell area")
        if represented == 0:
            raise ValueError(f"Empty represented cell support: {grid}")
        if represented > whole * (1 + 1e-8):
            raise ValueError("Represented cell area exceeds the whole cell")
        result[grid] = {
            "whole_m2": whole,
            "represented_m2": represented,
            "fraction": represented / whole,
        }
    return result
