"""Country decisions retain geometry and alias identity across mutations."""

import pytest

from bijux_pollenomics.collection.spatial import (
    classify_country,
    decide_country_attribution,
    geometry_to_representative_point,
)


def test_cache_rejects_type_only_coordinate_mutation() -> None:
    shape = {
        "type": "Polygon",
        "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]],
    }
    boundaries = {
        "Sweden": {
            "type": "FeatureCollection",
            "features": [{"type": "Feature", "geometry": shape, "properties": {}}],
        }
    }
    assert classify_country(0.5, 0.5, boundaries) == "Sweden"
    assert classify_country(0.5, 0.5, boundaries) == "Sweden"
    shape["coordinates"][0][1][0] = True
    assert classify_country(0.5, 0.5, boundaries) == ""
    shape["coordinates"][0][1][0] = 1
    assert classify_country(0.5, 0.5, boundaries) == "Sweden"
    shape["type"] = "MultiPolygon"
    assert classify_country(0.5, 0.5, boundaries) == ""


@pytest.mark.parametrize("reverse", [False, True])
def test_conflicting_normalized_aliases_are_rejected(reverse: bool) -> None:
    aliases = [(" X ", "Sweden"), ("x", "Norway")]
    if reverse:
        aliases.reverse()
    with pytest.raises(ValueError, match="alias"):
        decide_country_attribution(
            0.0,
            0.0,
            {},
            boundary_artifact_digest="source",
            boundary_version="v",
            raw_country="x",
            raw_country_aliases=dict(aliases),
        )


def test_equivalent_aliases_remain_valid() -> None:
    boundaries = {
        "Sweden": {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {},
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]],
                    },
                }
            ],
        }
    }
    decision = decide_country_attribution(
        0.5,
        0.5,
        boundaries,
        boundary_artifact_digest="source",
        boundary_version="v",
        raw_country="SE",
        raw_country_aliases={"SE": "Sweden", " se ": "sweden"},
    )
    assert decision.decision_status == "assigned"
    assert decision.raw_country_comparison == "agrees"


def test_point_cannot_use_nested_coordinate_fallback() -> None:
    assert (
        geometry_to_representative_point(
            {"type": "Point", "coordinates": [[1, 2], [3, 4]]}
        )
        is None
    )
    assert geometry_to_representative_point(
        {"type": "Point", "coordinates": [1, 2]}
    ) == (1.0, 2.0, "Point")


@pytest.mark.parametrize(
    ("kind", "coordinates"),
    [
        ("LineString", [[[1, 2], [3, 4]]]),
        ("Polygon", [[1, 2], [3, 4]]),
        ("MultiPolygon", [[[1, 2], [3, 4]]]),
        ("Unknown", [[1, 2], [3, 4]]),
    ],
)
def test_fallback_refuses_wrong_geometry_nesting(
    kind: str, coordinates: object
) -> None:
    assert (
        geometry_to_representative_point({"type": kind, "coordinates": coordinates})
        is None
    )
