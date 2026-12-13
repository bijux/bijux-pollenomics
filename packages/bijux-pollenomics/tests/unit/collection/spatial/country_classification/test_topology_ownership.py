"""Boundary review and containment share closure and protected topology."""

from copy import deepcopy
from typing import Any

import pytest

from bijux_pollenomics.collection.spatial import classify_country
from bijux_pollenomics.collection.spatial.country_classification.boundary_distance import (
    point_on_geometry_boundary,
)
from bijux_pollenomics.collection.spatial.country_classification.topology import (
    polygons_from_geometry,
)


def geometry(closed: bool) -> dict[str, Any]:
    ring = [[13.0, 56.0], [14.0, 56.0], [14.0, 58.0], [13.0, 58.0]]
    if closed:
        ring.append(ring[0])
    return {"type": "Polygon", "coordinates": [ring]}


@pytest.mark.parametrize(
    "point", [(13.0, 57.0), (14.0, 57.0), (13.5, 56.0), (13.5, 58.0)]
)
def test_open_and_closed_country_rings_use_same_boundary(
    point: tuple[float, float],
) -> None:
    for closed in (False, True):
        shape = geometry(closed)
        countries = {
            "Sweden": {
                "type": "FeatureCollection",
                "features": [{"type": "Feature", "geometry": shape, "properties": {}}],
            }
        }
        assert point_on_geometry_boundary(*point, shape, epsilon=0)
        assert classify_country(*point, countries) == ""
        assert classify_country(13.5, 57.0, countries) == "Sweden"


def test_mutating_returned_rings_cannot_mutate_cache_but_source_edit_invalidates() -> (
    None
):
    shape = geometry(True)
    original = deepcopy(shape)
    countries = {
        "Sweden": {
            "type": "FeatureCollection",
            "features": [{"type": "Feature", "geometry": shape, "properties": {}}],
        }
    }
    assert classify_country(13.5, 57.0, countries) == "Sweden"
    parsed = polygons_from_geometry(shape)
    parsed[0][0][:] = [(x + 20, y) for x, y in parsed[0][0]]
    assert shape == original
    assert classify_country(13.5, 57.0, countries) == "Sweden"
    assert polygons_from_geometry(shape)[0][0][0] == (13.0, 56.0)
    shape["coordinates"] = [[[x + 20, y] for x, y in original["coordinates"][0]]]
    assert classify_country(13.5, 57.0, countries) == ""
