"""Enclose fixed-support cereal centroids under joint finite scenarios.

Coordinates and linear distortion factors are declarations, not GIS validation.
The caller must qualify projection, areas, and the spatial support independently.
"""

from dataclasses import dataclass
from fractions import Fraction as Q

from pyproj import CRS
from pyproj.exceptions import CRSError


@dataclass(frozen=True, slots=True)
class Cell:
    """A fixed cell center and rectangular bounds on subcell location, in metres."""

    identity: str
    x: Q
    y: Q
    radius_x: Q
    radius_y: Q


@dataclass(frozen=True, slots=True)
class Cover:
    """Jointly admitted terrestrial area and cereal fraction for one cell."""

    cell: str
    land_area: Q
    fraction: Q


@dataclass(frozen=True, slots=True)
class Scenario:
    """Paired periods with shared chronology, calibration and geometry identity."""

    identity: str
    chronology: str
    calibration: str
    geometry: str
    before_period: str
    after_period: str
    before: tuple[Cover, ...]
    after: tuple[Cover, ...]


@dataclass(frozen=True, slots=True)
class Box:
    xmin: Q
    xmax: Q
    ymin: Q
    ymax: Q
    cereal_area: Q | None


@dataclass(frozen=True, slots=True)
class ScenarioBounds:
    identity: str
    before: Box
    after: Box
    distance_squared_lower: Q
    distance_squared_upper: Q


@dataclass(frozen=True, slots=True)
class Result:
    scenarios: tuple[ScenarioBounds, ...]
    before: Box
    after: Box
    distance_squared_lower: Q
    distance_squared_upper: Q


def _name(value: object) -> bool:
    return isinstance(value, str) and bool(value) and value == value.strip()


def _fraction(value: object) -> bool:
    return type(value) is Q


def _metric_projection(value: object) -> bool:
    """Admit the declared toy grid or a projected CRS with metre axes."""
    if not _name(value):
        return False
    if value in {"synthetic metre grid", "synthetic projected metres"}:
        return True
    try:
        crs = CRS.from_user_input(value)
    except CRSError:
        return False
    return bool(
        crs.is_projected
        and len(crs.axis_info) == 2
        and all(axis.unit_conversion_factor == 1 for axis in crs.axis_info)
    )


def _centroid(cells: tuple[Cell, ...], records: tuple[Cover, ...]) -> Box:
    if type(records) is not tuple or len(records) != len(cells):
        raise ValueError("every fixed-support cell requires a land and cover record")
    if any(type(record) is not Cover for record in records):
        raise ValueError("cover records must be typed")
    by_id = {r.cell: r for r in records}
    if len(by_id) != len(records) or set(by_id) != {c.identity for c in cells}:
        raise ValueError("missing, duplicated or foreign support cell")
    if any(
        not _fraction(r.land_area)
        or not _fraction(r.fraction)
        or r.land_area < 0
        or not 0 <= r.fraction <= 1
        for r in records
    ):
        raise ValueError("land area and cereal fractions must be exact and valid")
    weights = [by_id[c.identity].land_area * by_id[c.identity].fraction for c in cells]
    total = sum(weights, Q(0))
    if total <= 0:
        raise ValueError("zero compatible cereal area has no centroid")
    return Box(
        sum((w * (c.x - c.radius_x) for c, w in zip(cells, weights, strict=True)), Q(0))
        / total,
        sum((w * (c.x + c.radius_x) for c, w in zip(cells, weights, strict=True)), Q(0))
        / total,
        sum((w * (c.y - c.radius_y) for c, w in zip(cells, weights, strict=True)), Q(0))
        / total,
        sum((w * (c.y + c.radius_y) for c, w in zip(cells, weights, strict=True)), Q(0))
        / total,
        total,
    )


def _distance(a: Box, b: Box) -> tuple[Q, Q]:
    # Squared Euclidean box distance: an outer enclosure, not necessarily attained.
    dx_min = max(Q(0), a.xmin - b.xmax, b.xmin - a.xmax)
    dy_min = max(Q(0), a.ymin - b.ymax, b.ymin - a.ymax)
    dx_max = max(abs(a.xmin - b.xmax), abs(a.xmax - b.xmin))
    dy_max = max(abs(a.ymin - b.ymax), abs(a.ymax - b.ymin))
    return dx_min * dx_min + dy_min * dy_min, dx_max * dx_max + dy_max * dy_max


def _union(boxes: tuple[Box, ...]) -> Box:
    return Box(
        min(b.xmin for b in boxes),
        max(b.xmax for b in boxes),
        min(b.ymin for b in boxes),
        max(b.ymax for b in boxes),
        None,
    )


def enclose(
    cells: tuple[Cell, ...],
    scenarios: tuple[Scenario, ...],
    *,
    crs: str,
    distance_lower_factor: Q,
    distance_upper_factor: Q,
) -> Result:
    """Return outer centroid and ground-distance-squared bounds, never a fabricated point.

    CRS must name a caller-qualified metric projection. The factors bound physical
    distance between possible centroid points divided by planar coordinate distance.
    A zero-area admissible scenario invalidates the entire centroid query.
    """
    if not _metric_projection(crs):
        raise ValueError("a qualified metric projected CRS is required")
    if (
        not _fraction(distance_lower_factor)
        or not _fraction(distance_upper_factor)
        or not 0 < distance_lower_factor <= distance_upper_factor
    ):
        raise ValueError("qualified positive distance-distortion factors are required")
    if type(cells) is not tuple or not cells or any(type(c) is not Cell for c in cells):
        raise ValueError("nonempty typed fixed support is required")
    if any(
        not _name(c.identity)
        or any(not _fraction(v) for v in (c.x, c.y, c.radius_x, c.radius_y))
        or c.radius_x < 0
        or c.radius_y < 0
        for c in cells
    ) or len({c.identity for c in cells}) != len(cells):
        raise ValueError("fixed support has invalid identities or subcell bounds")
    if (
        type(scenarios) is not tuple
        or not scenarios
        or any(type(s) is not Scenario for s in scenarios)
    ):
        raise ValueError("nonempty joint scenarios are required")
    if any(
        not all(_name(v) for v in (s.identity, s.chronology, s.calibration, s.geometry))
        for s in scenarios
    ) or len({s.identity for s in scenarios}) != len(scenarios):
        raise ValueError("joint scenario identities are required")
    period_pair = (scenarios[0].before_period, scenarios[0].after_period)
    if (
        not all(_name(period) for period in period_pair)
        or period_pair[0] == period_pair[1]
        or any((s.before_period, s.after_period) != period_pair for s in scenarios)
    ):
        raise ValueError("joint scenarios require the same distinct period supports")
    results = []
    for scenario in scenarios:
        before, after = (
            _centroid(cells, scenario.before),
            _centroid(cells, scenario.after),
        )
        lower, upper = _distance(before, after)
        results.append(
            ScenarioBounds(
                scenario.identity,
                before,
                after,
                lower * distance_lower_factor**2,
                upper * distance_upper_factor**2,
            )
        )
    rows = tuple(results)
    return Result(
        rows,
        _union(tuple(r.before for r in rows)),
        _union(tuple(r.after for r in rows)),
        min(r.distance_squared_lower for r in rows),
        max(r.distance_squared_upper for r in rows),
    )
