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
