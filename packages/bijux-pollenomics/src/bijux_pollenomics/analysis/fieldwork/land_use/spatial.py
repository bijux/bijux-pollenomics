from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any

from bijux_pollenomics.collection.spatial.country_classification.validation import (
    coordinate_refusal_reason,
)
from bijux_pollenomics.core.geospatial.geojson import parse_polygon

from .models import _Target as Target

TARGET_COVERAGE_RULE = (
    "Every governed named lake or wetland and every additional ranked "
    "SVAR lake stays in scope. Rectangular LandClim cells include their "
    "west and south edges and exclude east and north edges; an exterior "
    "maximum without an adjacent cell is outside the grid. Ambiguous "
    "same-window ownership is refused. Targets outside the governed "
    "grid retain a decision row but receive no fabricated temporal values."
)


def require_target_coordinates(target: Target) -> None:
    """Refuse invalid target coordinates before assigning any grid disposition."""
    reason = coordinate_refusal_reason(target.longitude, target.latitude)
    if reason is not None:
        raise ValueError(
            f"LandClim target {target.requested_name!r} has invalid coordinates: {reason}"
        )


def require_unique_grid_windows(
    target: Target, features: Sequence[dict[str, object]]
) -> None:
    """Refuse more than one selected modeled cell for a target/window."""
    windows: set[tuple[int, int]] = set()
    parents: set[str] = set()
    for feature in features:
        properties: Any = feature["properties"]
        parent = properties.get("parent_grid_record_id")
        if not isinstance(parent, str) or not parent or parent != parent.strip():
            raise ValueError(
                f"LandClim target {target.requested_name!r} has no canonical grid identity"
            )
        parents.add(parent)
        window = (int(properties["time_start_bp"]), int(properties["time_end_bp"]))
        if window in windows:
            raise ValueError(
                f"LandClim target {target.requested_name!r} has ambiguous grid ownership "
                f"for window {window[0]}–{window[1]} BP"
            )
        windows.add(window)
    if len(parents) > 1:
        raise ValueError(
            f"LandClim target {target.requested_name!r} has ambiguous grid ownership across windows"
        )


def polygon_contains(geometry, *, longitude: float, latitude: float) -> bool:  # type: ignore[no-untyped-def]
    """Assign rectangular cells west/south inclusive and east/north exclusive.

    A point on an exterior maximum is outside this cell unless an adjacent
    cell owns it. Nonrectangular, holed or malformed polygons are refused.
    """
    reason = coordinate_refusal_reason(longitude, latitude)
    if reason is not None:
        raise ValueError(f"LandClim target has invalid coordinates: {reason}")
    if not isinstance(geometry, Mapping) or geometry.get("type") != "Polygon":
        raise ValueError("LandClim cell requires a rectangle polygon")
    coordinates = geometry.get("coordinates")
    polygon = parse_polygon(coordinates)
    if polygon is None or len(polygon) != 1 or len(polygon[0]) != 5:
        raise ValueError("LandClim cell requires one closed rectangle ring")
    if not isinstance(coordinates, Sequence) or any(
        not isinstance(point, Sequence) or len(point) != 2 for point in coordinates[0]
    ):
        raise ValueError("LandClim rectangle positions require longitude and latitude")
    ring = polygon[0]
    xs = {point[0] for point in ring[:-1]}
    ys = {point[1] for point in ring[:-1]}
    if (
        ring[0] != ring[-1]
        or len(xs) != 2
        or len(ys) != 2
        or len(set(ring[:-1])) != 4
        or max(xs) - min(xs) >= 180
        or any(coordinate_refusal_reason(x, y) is not None for x, y in ring)
        or any(
            (a[0] == b[0]) == (a[1] == b[1])
            for a, b in zip(ring, ring[1:], strict=False)
        )
    ):
        raise ValueError("LandClim cell requires a valid non-wrapping rectangle")
    return min(xs) <= longitude < max(xs) and min(ys) <= latitude < max(ys)


def within_radius(
    target: Target,
    *,
    latitude: float,
    longitude: float,
    distance_km: Callable[..., float],
    context_radius_km: int,
) -> bool:
    """Use the unrounded Haversine result with an inclusive distance limit."""
    if coordinate_refusal_reason(longitude, latitude) is not None:
        return False
    if coordinate_refusal_reason(target.longitude, target.latitude) is not None:
        return False
    return (
        distance_km(
            latitude_a=target.latitude,
            longitude_a=target.longitude,
            latitude_b=latitude,
            longitude_b=longitude,
        )
        <= context_radius_km
    )
