"""Screen proximity against the registered modern SVAR surface in projected metres."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cache
import math

from pyproj import Transformer
from pyproj.enums import TransformDirection
from shapely import (  # type: ignore[import-untyped]
    Geometry,
    MultiPolygon,
    Point,
    Polygon,
    STRtree,
)

from ...core.geospatial.geojson import Position, parse_position
from .candidate_accounting import LakeRow

POLYGON_TYPES = frozenset({"Polygon", "MultiPolygon"})
DISTANCE_METHOD = "nearest_svar_water_surface_epsg_3006"
ANCHOR_METHOD = "normalized_water_surface_point_epsg_3006"
# The capture-to-CRS84-to-grid transform introduces roundoff. This tolerance
# describes a computational threshold boundary, not source position accuracy.
BOUNDARY_METRES = 1e-6


@cache
def _projection() -> Transformer:
    return Transformer.from_crs("OGC:CRS84", "EPSG:3006", always_xy=True)


def _project(longitude: float, latitude: float) -> Position | None:
    transformer = _projection()
    crs = transformer.target_crs
    area = crs.area_of_use if crs is not None else None
    if area is None or not (
        area.west <= longitude <= area.east and area.south <= latitude <= area.north
    ):
        return None
    easting, northing = transformer.transform(longitude, latitude)
    if math.isfinite(easting) and math.isfinite(northing):
        return float(easting), float(northing)
    return None


def _ring(value: object) -> list[Position] | None:
    if not isinstance(value, list):
        return None
    result = []
    for coordinate in value:
        if not isinstance(coordinate, list) or len(coordinate) != 2:
            return None
        position = parse_position(coordinate)
        projected = _project(*position) if position is not None else None
        if projected is None:
            return None
        result.append(projected)
    if len(result) >= 4 and result[0] == result[-1]:
        return result
    return None


def _polygon(value: object) -> Polygon | None:
    if not isinstance(value, list) or not value:
        return None
    rings = []
    for member in value:
        ring = _ring(member)
        if ring is None:
            return None
        rings.append(ring)
    return Polygon(rings[0], rings[1:])


def _shape(row: LakeRow) -> Geometry | None:
    geometry = row["feature"].get("geometry")
    if not isinstance(geometry, dict):
        return None
    coords = geometry.get("coordinates")
    if geometry.get("type") == "Polygon":
        return _polygon(coords)
    if (
        geometry.get("type") != "MultiPolygon"
        or not isinstance(coords, list)
        or not coords
    ):
        return None
    polygons = []
    for member in coords:
        polygon = _polygon(member)
        if polygon is None:
            return None
        polygons.append(polygon)
    return MultiPolygon(polygons)


@dataclass(frozen=True)
class SurfaceScreen:
    """Index source footprints and independently account for unavailable topology."""

    rows: tuple[LakeRow, ...]
    surfaces: STRtree
    invalid_bounds: STRtree
    refusals: Counter[str]
    unavailable: bool
    locations: dict[int, Position]

    def nearby(
        self, longitude: float, latitude: float, limit_metres: float
    ) -> tuple[list[tuple[float, LakeRow]], str | None]:
        """Return projected distances and refuse ambiguous competing support."""
        position = _project(longitude, latitude)
        if position is None:
            return [], "point_outside_svar_distance_domain"
        point = Point(*position)
        outer_limit = limit_metres + BOUNDARY_METRES
        if self.unavailable or len(
            self.invalid_bounds.query(point, predicate="dwithin", distance=outer_limit)
        ):
            return [], "unresolved_lake_geometry"
        candidates = []
        for index in self.surfaces.query(
            point, predicate="dwithin", distance=outer_limit
        ):
            distance = float(self.surfaces.geometries[index].distance(point))
            candidates.append((distance, self.rows[index]))
        if (
            candidates
            and abs(min(distance for distance, _ in candidates) - limit_metres)
            <= BOUNDARY_METRES
        ):
            return [], "distance_threshold_unresolved"
        return [(distance / 1000.0, row) for distance, row in candidates], None


def prepare_surface_screen(rows: Sequence[LakeRow]) -> SurfaceScreen:
    """Prepare valid full surfaces, without repairing invalid source rings."""
    selected = []
    shapes = []
    uncertain = []
    refusals: Counter[str] = Counter()
    locations = {}
    for row in rows:
        if row["source_geometry_type"] == "Point":
            locations[id(row)] = row["longitude"], row["latitude"]
            continue
        shape = _shape(row)
        if shape is None or shape.is_empty:
            refusals["unavailable_projected_geometry"] += 1
        elif not shape.is_valid:
            refusals["invalid_polygon_topology"] += 1
            uncertain.append(shape.envelope)
        else:
            shape = shape.normalize()
            anchor = shape.representative_point()
            longitude, latitude = _projection().transform(
                anchor.x,
                anchor.y,
                direction=TransformDirection.INVERSE,
            )
            longitude, latitude = float(longitude), float(latitude)
            if not (
                math.isfinite(longitude)
                and math.isfinite(latitude)
                and shape.covers(anchor)
            ):
                refusals["surface_anchor_unavailable"] += 1
                uncertain.append(shape.envelope)
                continue
            selected.append(row)
            shapes.append(shape)
            locations[id(row)] = longitude, latitude
    return SurfaceScreen(
        tuple(selected),
        STRtree(shapes),
        STRtree(uncertain),
        refusals,
        bool(refusals["unavailable_projected_geometry"]),
        locations,
    )
