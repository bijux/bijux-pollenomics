from __future__ import annotations

from collections.abc import Callable

from bijux_pollenomics.collection.spatial.country_classification.validation import (
    coordinate_refusal_reason,
)

from .models import _Target as Target


def polygon_contains(geometry, *, longitude: float, latitude: float) -> bool:  # type: ignore[no-untyped-def]
    coordinates = geometry.get("coordinates", [])
    if geometry.get("type") != "Polygon" or not coordinates:
        return False
    ring = coordinates[0]
    longitudes = [float(point[0]) for point in ring]
    latitudes = [float(point[1]) for point in ring]
    return min(longitudes) <= longitude <= max(longitudes) and min(
        latitudes
    ) <= latitude <= max(latitudes)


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
