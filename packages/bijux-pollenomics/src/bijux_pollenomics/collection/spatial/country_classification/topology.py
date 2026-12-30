"""Mutation-aware preparation of reusable country-boundary topology."""

from __future__ import annotations

from collections import OrderedDict
from copy import deepcopy
from dataclasses import dataclass
import marshal
from threading import RLock

from ....core.geospatial.geojson import (
    JsonObject,
    Polygon,
    parse_multipolygon,
    parse_polygon,
)

_CACHE_CAPACITY = 512
BoundarySegment = tuple[float, float, float, float, float, float, float, float]


@dataclass(frozen=True, slots=True)
class _PreparedGeometry:
    source: JsonObject
    geometry_type: object
    coordinate_snapshot: bytes
    polygons: tuple[Polygon, ...]
    boundary_segments: tuple[BoundarySegment, ...]


_PREPARED_GEOMETRIES: OrderedDict[int, _PreparedGeometry] = OrderedDict()
_PREPARATION_LOCK = RLock()


def polygons_from_geometry(geometry: JsonObject) -> tuple[Polygon, ...]:
    """Return independent parsed polygons while tracking source mutations."""
    with _PREPARATION_LOCK:
        return deepcopy(_cached_polygons_from_geometry(geometry))


def boundary_segments_from_geometry(
    geometry: JsonObject,
) -> tuple[BoundarySegment, ...]:
    """Return boundary segments and their precomputed axis-aligned bounds."""
    with _PREPARATION_LOCK:
        return _prepare_geometry(geometry).boundary_segments


def _polygons_for_reading(geometry: JsonObject) -> tuple[Polygon, ...]:
    """Provide internal read-only access without copying large country rings."""
    with _PREPARATION_LOCK:
        return _cached_polygons_from_geometry(geometry)


def _cached_polygons_from_geometry(geometry: JsonObject) -> tuple[Polygon, ...]:
    return _prepare_geometry(geometry).polygons


def _coordinate_snapshot(coordinates: object) -> bytes | None:
    """Encode typed coordinate values without object-identity references."""
    if not isinstance(coordinates, (list, tuple)):
        return None
    try:
        return marshal.dumps(coordinates, 2)
    except (TypeError, ValueError, OverflowError):
        return None


def _prepare_geometry(geometry: JsonObject) -> _PreparedGeometry:
    geometry_type = geometry.get("type")
    coordinates = geometry.get("coordinates", [])
    snapshot = _coordinate_snapshot(coordinates)
    key = id(geometry)
    cached = _PREPARED_GEOMETRIES.get(key)
    if (
        cached is not None
        and cached.source is geometry
        and cached.geometry_type == geometry_type
        and snapshot is not None
        and cached.coordinate_snapshot == snapshot
    ):
        _PREPARED_GEOMETRIES.move_to_end(key)
        return cached

    polygons = _parse_polygons(geometry_type, coordinates)
    prepared = _PreparedGeometry(
        source=geometry,
        geometry_type=geometry_type,
        coordinate_snapshot=snapshot or b"",
        polygons=polygons,
        boundary_segments=tuple(
            (
                start[0],
                start[1],
                end[0],
                end[1],
                min(start[0], end[0]),
                max(start[0], end[0]),
                min(start[1], end[1]),
                max(start[1], end[1]),
            )
            for polygon in polygons
            for ring in polygon
            for start, end in zip(ring, ring[1:], strict=False)
        ),
    )
    if snapshot is not None:
        _PREPARED_GEOMETRIES[key] = prepared
        _PREPARED_GEOMETRIES.move_to_end(key)
        if len(_PREPARED_GEOMETRIES) > _CACHE_CAPACITY:
            _PREPARED_GEOMETRIES.popitem(last=False)
    return prepared


def _parse_polygons(geometry_type: object, coordinates: object) -> tuple[Polygon, ...]:
    polygons: tuple[Polygon, ...]
    if geometry_type == "Polygon":
        polygon = parse_polygon(coordinates)
        polygons = (polygon,) if polygon is not None else ()
    elif geometry_type == "MultiPolygon":
        polygons = tuple(parse_multipolygon(coordinates) or ())
    else:
        return ()
    # Use the same closing edge for containment and boundary review.
    for polygon in polygons:
        for ring in polygon:
            if ring and ring[0] != ring[-1]:
                ring.append(ring[0])
    return polygons
