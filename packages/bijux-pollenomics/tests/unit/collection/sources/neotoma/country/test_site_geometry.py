"""Native geometry decoding refuses ambiguous owners and lossy numeric tokens."""

from __future__ import annotations

import pytest

from bijux_pollenomics.collection.sources.neotoma.country.decisions import (
    build_neotoma_context_country_decisions,
)
from bijux_pollenomics.collection.sources.neotoma.country.site_geometry import (
    classify_neotoma_site_country,
    neotoma_site_representative_point,
)


@pytest.mark.parametrize(
    "geography",
    [
        '{"type":"Point","coordinates":[99,99],"coordinates":[2,2]}',
        '{"type":"Point","coordinates":[1e-9999,2]}',
        '{"type":"Point","coordinates":[2,2],"source":{"id":1,"id":2}}',
    ],
)
def test_ambiguous_or_lossy_geography_cannot_select_a_point_or_country(
    geography: str,
) -> None:
    site: dict[str, object] = {"siteid": 1, "geography": geography}
    assert neotoma_site_representative_point(site) is None
    assert classify_neotoma_site_country(site, (-10, -10, 10, 10), {}) == ""
    assert site["geography"] == geography
    boundaries: dict[str, dict[str, object]] = {
        "Sweden": {
            "features": [
                {
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [[[0, 0], [3, 0], [3, 3], [0, 3], [0, 0]]],
                    }
                }
            ]
        }
    }
    decision = build_neotoma_context_country_decisions([site], boundaries)["1"]
    assert decision.derived_country is None
    assert decision.decision_status == "refused"
    assert decision.refusal_reason == "invalid_site_geometry"


@pytest.mark.parametrize("geography", [None, "", "broken", "[]", "null", "true"])
def test_missing_or_invalid_geometry_keeps_existing_unavailable_posture(
    geography: object,
) -> None:
    assert neotoma_site_representative_point({"geography": geography}) is None


def test_native_zero_and_regular_point_keep_their_values() -> None:
    assert neotoma_site_representative_point(
        {"geography": '{"type":"Point","coordinates":[0,2]}'}
    ) == (0.0, 2.0, "Point")


@pytest.mark.parametrize("geometry_type", ["Polygon", "MultiPolygon"])
@pytest.mark.parametrize(
    ("first", "last"),
    [
        ("1.0000000000000001,1", "1.0,1"),
        ("1,1.0000000000000001", "1,1.0"),
        ("1,1,1.0000000000000001", "1,1,1.0"),
    ],
)
def test_ring_closure_requires_equal_source_numeric_values(
    geometry_type: str, first: str, last: str
) -> None:
    ring = f"[[{first}],[2,1],[2,2],[{last}]]"
    coordinates = f"[{ring}]" if geometry_type == "Polygon" else f"[[{ring}]]"
    geography = f'{{"type":"{geometry_type}","coordinates":{coordinates}}}'
    assert neotoma_site_representative_point({"geography": geography}) is None


@pytest.mark.parametrize("geometry_type", ["Polygon", "MultiPolygon"])
def test_ring_closure_accepts_equivalent_numeric_spellings(geometry_type: str) -> None:
    ring = "[[1,1.0,1e0],[2,1,1],[2,2,1],[1e0,1,1.00]]"
    coordinates = f"[{ring}]" if geometry_type == "Polygon" else f"[[{ring}]]"
    geography = f'{{"type":"{geometry_type}","coordinates":{coordinates}}}'
    assert neotoma_site_representative_point({"geography": geography}) is not None


def test_ring_closure_refuses_unbounded_numeric_exponent() -> None:
    geography = '{"type":"Polygon","coordinates":[[[0e999999999999999999999,0],[2,0],[2,2],[0,0]]]}'
    assert neotoma_site_representative_point({"geography": geography}) is None


def test_polygon_metadata_does_not_inherit_ring_exponent_limit() -> None:
    geography = '{"type":"Polygon","coordinates":[[[0,0],[2,0],[2,2],[0,0]]],"metadata":0e10001}'
    assert neotoma_site_representative_point({"geography": geography}) is not None


@pytest.mark.parametrize("geometry_type", ["Polygon", "MultiPolygon"])
def test_polygon_hole_requires_exact_source_closure(geometry_type: str) -> None:
    rings = "[[0,0],[3,0],[3,3],[0,0]],[[1.0000000000000001,1],[2,1],[2,2],[1.0,1]]"
    coordinates = f"[{rings}]" if geometry_type == "Polygon" else f"[[{rings}]]"
    geography = f'{{"type":"{geometry_type}","coordinates":{coordinates}}}'
    assert neotoma_site_representative_point({"geography": geography}) is None


@pytest.mark.parametrize("exponent,accepted", [("10000", True), ("10001", False)])
def test_polygon_decimal_exponent_limit(exponent: str, accepted: bool) -> None:
    geography = (
        '{"type":"Polygon","coordinates":[[[0e' + exponent + ",0],[2,0],[2,2],[0,0]]]}"
    )
    assert (
        neotoma_site_representative_point({"geography": geography}) is not None
    ) is accepted


@pytest.mark.parametrize(
    "geography",
    [
        '{"type":"Polygon","coordinates":[[[0,0],[2,0],[2,2],[0,0]]],"coordinates":[]}',
        '{"type":"Polygon","coordinates":[[[0,0],[2,0],[2,2],[0,0]]],"extra":NaN}',
    ],
)
def test_polygon_exact_check_keeps_native_json_refusals(geography: str) -> None:
    assert neotoma_site_representative_point({"geography": geography}) is None


@pytest.mark.parametrize("geometry_type", ["Point", "LineString"])
def test_non_polygon_geometry_keeps_existing_zero_exponent_support(
    geometry_type: str,
) -> None:
    coordinates = "[0e10001,1]" if geometry_type == "Point" else "[[0e10001,1],[2,1]]"
    geography = f'{{"type":"{geometry_type}","coordinates":{coordinates}}}'
    assert neotoma_site_representative_point({"geography": geography}) is not None


@pytest.mark.parametrize(
    "geography",
    [
        '{"type":"Point","coordinates":[[1,1],[2,2]]}',
        '{"type":"Point","coordinates":[1,1,true]}',
        '{"type":"Point","coordinates":[1,1,"bad"]}',
        '{"type":"Point","coordinates":[1,1,null]}',
        '{"type":"Point","coordinates":[1,1,1e999]}',
        '{"type":"Polygon","coordinates":[[[0,0,true],[2,0,1],[2,2,1],[0,0,true]]]}',
        '{"type":"MultiPolygon","coordinates":[[[[0,0,1],[2,0,1],[2,2,"bad"],[0,0,1]]]]}',
        '{"type":"Polygon","coordinates":[[[0,0,1],[2,0,1],[2,2,1],[0,0,2]]]}',
        '{"type":"Polygon","coordinates":[[[0,0,1],[2,0,1],[2,2,1],[0,0]]]}',
        '{"type":"MultiPolygon","coordinates":[[[[0,0,1],[2,0,1],[2,2,1],[0,0,2]]]]}',
        '{"type":"LineString","coordinates":[[1,1],[2,"bad"]]}',
        '{"type":"Unknown","coordinates":[[1,1],[2,"bad"]]}',
        '{"type":"MultiPoint","coordinates":[[1,1],[]]}',
        '{"type":"LineString","coordinates":[[1,1],[2,2,true]]}',
        '{"type":"Polygon","coordinates":[[[1,1],[2,1],[2,"bad"],[1,1]]]}',
        '{"type":"MultiPolygon","coordinates":[[[[1,1],[2,1],[2,"bad"],[1,1]]]]}',
        '{"type":"Polygon","coordinates":[[[1,1],[2,1],[2,2]]]}',
        '{"type":"MultiPolygon","coordinates":[[[[1,1],[2,1],[2,2]]]]}',
        '{"type":"Polygon","coordinates":[[[0,0],[2,0],[2,2],[0,2],[0,0]],[]]}',
        '{"type":"Polygon","coordinates":[[[0,0],[2,0],[2,2],[0,2]]]}',
    ],
)
def test_malformed_geometries_do_not_supply_source_points(
    geography: str,
) -> None:
    from bijux_pollenomics.analysis.propagation.source_chronology.admission import (
        source_coordinate,
    )
    from bijux_pollenomics.reporting.map_document.evidence_projection.neotoma_site_binding import (
        validate_neotoma_site_binding,
    )

    source = {"siteid": 1, "sitename": "Example", "geography": geography}
    site = {
        "source_payload": source,
        "source_site_id": 1,
        "derived_country": "Sweden",
        "country_decision_status": "assigned",
    }
    assert neotoma_site_representative_point(source) is None
    assert classify_neotoma_site_country(source, (0, 0, 3, 3), {}) == ""
    decision = build_neotoma_context_country_decisions([source], {})["1"]
    assert decision.decision_status == "refused"
    assert decision.refusal_reason == "invalid_site_geometry"
    assert source_coordinate(site) is None
    with pytest.raises(ValueError, match="source is unavailable"):
        validate_neotoma_site_binding({}, site)
    assert source["geography"] == geography


def test_supported_geometries_and_unknown_fallback_remain_available() -> None:
    for geography, expected in [
        ('{"type":"Point","coordinates":[1,2]}', (1.0, 2.0, "Point")),
        ('{"type":"Point","coordinates":[1,2,3]}', (1.0, 2.0, "Point")),
        (
            '{"type":"Polygon","coordinates":[[[0,0,1],[2,0,1],[2,2,1],[0,2,1],[0,0,1]]]}',
            (1.0, 1.0, "Polygon"),
        ),
        (
            '{"type":"MultiPolygon","coordinates":[[[[0,0,1],[2,0,1],[2,2,1],[0,2,1],[0,0,1]]]]}',
            (1.0, 1.0, "MultiPolygon"),
        ),
        (
            '{"type":"Polygon","coordinates":[[[0,0],[2,0],[2,2],[0,2],[0,0]]]}',
            (1.0, 1.0, "Polygon"),
        ),
        (
            '{"type":"MultiPolygon","coordinates":[[[[0,0],[2,0],[2,2],[0,2],[0,0]]]]}',
            (1.0, 1.0, "MultiPolygon"),
        ),
        ('{"type":"LineString","coordinates":[[0,0],[2,2]]}', (1.0, 1.0, "LineString")),
        ('{"type":"Unknown","coordinates":[[[0,0],[2,2]]]}', (1.0, 1.0, "Unknown")),
        (
            '{"type":"LineString","coordinates":[[0,0,5],[2,2,6]]}',
            (1.0, 1.0, "LineString"),
        ),
    ]:
        assert neotoma_site_representative_point({"geography": geography}) == expected


@pytest.mark.parametrize(
    "latitude", ["91", "90.00000000000000001", "-90.00000000000000001"]
)
def test_out_of_range_vertex_cannot_be_hidden_by_polygon_center(latitude: str) -> None:
    geometry = (
        '{"type":"Polygon","coordinates":[[[12,23,4],[14,23,4],[14,'
        + latitude
        + ",4],[12,23,4]]]}"
    )
    assert neotoma_site_representative_point({"geography": geometry}) is None


def test_pole_boundary_and_extra_ordinates_remain_admissible() -> None:
    geometry = (
        '{"type":"Polygon","coordinates":[[[12,23,4],[14,23,4],[14,90,4],[12,23,4]]]}'
    )
    assert neotoma_site_representative_point({"geography": geometry}) is not None


@pytest.mark.parametrize(
    "longitude", ["181", "180.00000000000000001", "-180.00000000000000001"]
)
def test_out_of_range_longitude_point_is_refused_before_rounding(
    longitude: str,
) -> None:
    geometry = '{"type":"Point","coordinates":[' + longitude + ",57,2]}"
    assert neotoma_site_representative_point({"geography": geometry}) is None
