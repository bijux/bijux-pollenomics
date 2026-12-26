"""Coordinate bands and provider-owned depth units do not imply physical identity."""

from __future__ import annotations

import json
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.swedish_source_use.profile_support import (
    latitude_band,
)


def geometry(points: Any) -> dict[str, str]:
    return {
        "geography": json.dumps(
            {
                "type": "Polygon",
                "crs": {"properties": {"name": "EPSG:4326"}},
                "coordinates": [points],
            }
        )
    }


def test_band_requires_whole_geometry_without_exposing_coordinates() -> None:
    assert latitude_band(geometry([[13, 56], [14, 57]])) == {
        "band": "[55,58) degrees north",
        "reason": "whole_source_geometry",
    }
    assert (
        latitude_band(geometry([[13, 59], [14, 61]]))["reason"]
        == "source_geometry_crosses_latitude_bands"
    )


@pytest.mark.parametrize(
    "points", [[], [[True, 56]], [[13, 91]], [[13, float("nan")]], [[13]], ["56"]]
)
def test_invalid_geometry_never_acquires_a_band(points: Any) -> None:
    assert latitude_band(geometry(points))["band"] == "unresolved"


@pytest.mark.parametrize(
    "latitude,expected",
    [
        (55, "[55,58) degrees north"),
        (58, "[58,61) degrees north"),
        (61, "[61,64) degrees north"),
        (64, "[64,67) degrees north"),
        (67, "at or north of 67 degrees north"),
        (54, "south of 55 degrees north"),
    ],
)
def test_requested_bands_retain_boundaries_and_outside_sites(
    latitude: int, expected: str
) -> None:
    assert latitude_band(geometry([[13, latitude]]))["band"] == expected
