"""Validate locality values shared by atlas admission and reporting."""

from __future__ import annotations

import math
from typing import cast


def validated_locality_values(
    payload: dict[str, object],
) -> tuple[tuple[str, ...], int, bool, float | None, float | None]:
    """Preserve explicit sample ownership, inclusion, and paired coordinates."""
    sample_ids = payload.get("sample_ids", [])
    if (
        not isinstance(sample_ids, list)
        or any(
            not isinstance(item, str) or not item or item != item.strip()
            for item in sample_ids
        )
        or len(sample_ids) != len(set(sample_ids))
    ):
        raise ValueError("Locality sample IDs must be distinct nonempty strings")
    sample_count = payload.get("sample_count", 0)
    if type(sample_count) is not int or sample_count != len(sample_ids):
        raise ValueError("Locality sample count must match sample IDs")
    inclusion = payload.get("nordic_inclusion", False)
    if type(inclusion) is not bool:
        raise TypeError("Locality Nordic inclusion must be a boolean")
    coordinates = payload.get("coordinates", {})
    if not isinstance(coordinates, dict):
        raise TypeError("Locality coordinates must be an object")

    def coordinate(key: str) -> float | None:
        value = coordinates.get(key)
        if value is None or value == "":
            return None
        if isinstance(value, bool) or not isinstance(value, (int, float, str)):
            raise TypeError("Locality coordinates must be numbers or null")
        return float(value)

    latitude, longitude = coordinate("latitude"), coordinate("longitude")
    if (latitude is None) != (longitude is None) or (
        latitude is not None
        and longitude is not None
        and (not math.isfinite(latitude) or not math.isfinite(longitude))
    ):
        raise ValueError("Locality coordinates must be a finite pair")
    return (
        tuple(cast(list[str], sample_ids)),
        cast(int, sample_count),
        cast(bool, inclusion),
        latitude,
        longitude,
    )
