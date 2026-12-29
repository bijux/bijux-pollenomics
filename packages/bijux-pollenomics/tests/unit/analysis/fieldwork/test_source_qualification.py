"""Area admission distinguishes unknown, invalid and observed zero."""

import pytest

from bijux_pollenomics.analysis.fieldwork.source_qualification import qualify_svar_area


@pytest.mark.parametrize(
    ("value", "unit", "result"),
    [
        (None, None, (None, "missing")),
        (False, None, (None, "invalid_type")),
        ("1", None, (None, "invalid_type")),
        (-1, None, (None, "negative")),
        (float("inf"), None, (None, "non_finite")),
        (1, "m2", (None, "unit_mismatch")),
        (0, "km2", (0.0, "unit_declared")),
        (1.5, None, (None, "unit_unverified")),
        (1.5, "km2", (1.5, "unit_declared")),
    ],
)
def test_area_literals(value: object, unit: object, result: object) -> None:
    assert qualify_svar_area(value, unit) == result


@pytest.mark.parametrize("field", ["time_start_bp", "time_end_bp", "time_mean_bp"])
@pytest.mark.parametrize("invalid", [True, float("nan"), float("inf"), "0", 1.5])
def test_context_loader_refuses_invalid_bp_literals_before_projection(
    tmp_path, field, invalid
) -> None:
    import json

    from bijux_pollenomics.analysis.fieldwork.evidence_richness.inputs import (
        _load_sweden_context_points,
    )

    feature = {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [13, 57]},
        "properties": {"country": "Sweden", "record_id": "fixture", field: invalid},
    }
    source = tmp_path / "points.json"
    source.write_text(json.dumps({"features": [feature]}))
    with pytest.raises(ValueError, match="integer or unavailable"):
        _load_sweden_context_points(source, country="Sweden")
    feature["properties"][field] = 0
    source.write_text(json.dumps({"features": [feature]}))
    assert getattr(_load_sweden_context_points(source, country="Sweden")[0], field) == 0
    del feature["properties"][field]
    source.write_text(json.dumps({"features": [feature]}))
    assert (
        getattr(_load_sweden_context_points(source, country="Sweden")[0], field) is None
    )


def test_pollen_coordinates_preserve_source_and_refuse_implicit_wrap(tmp_path):
    import hashlib
    import json

    from bijux_pollenomics.analysis.fieldwork.candidate_registry import (
        _load_pollen_points,
    )

    values = [
        ([180, 90], "boundary"),
        ([-180, -90], "other-boundary"),
        ([373, 57], "wrapped"),
        ([True, 57], "boolean"),
        (["13", 57], "text"),
        ([13, 91], "latitude"),
    ]
    features = [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": coordinates},
            "properties": {
                "country": "Sweden",
                "layer_key": "fixture",
                "record_id": name,
                "longitude_convention": "0_360" if name == "wrapped" else "WGS84",
            },
        }
        for coordinates, name in values
    ]
    source = tmp_path / "pollen.json"
    raw = json.dumps({"type": "FeatureCollection", "features": features}).encode()
    source.write_bytes(raw)
    points, review = _load_pollen_points([source])
    assert [row["source_record"] for row in points] == [
        "fixture:boundary",
        "fixture:other-boundary",
    ]
    assert review["refusal_counts"] == {
        "latitude_out_of_range": 1,
        "longitude_out_of_range": 1,
        "non_numeric_coordinate": 2,
    }
    assert review["sources"][0]["sha256"] == hashlib.sha256(raw).hexdigest()
    assert source.read_bytes() == raw


def test_compact_area_literal_is_retained_without_becoming_a_measurement(tmp_path):
    import json

    from bijux_pollenomics.analysis.fieldwork.candidate_registry import (
        build_sweden_lake_candidate_registry,
    )

    raw = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [13.0, 57.0]},
                "properties": {
                    "sjoid": "one",
                    "name": "Lake One",
                    "area_km2": True,
                    "area_unit": "km2",
                },
            }
        ],
    }
    path = tmp_path / "registry.json"
    path.write_text(json.dumps(raw))
    registry, _ = build_sweden_lake_candidate_registry(
        svar_geojson_path=path,
        pollen_geojson_paths=[],
        named_targets=["Lake One"],
        generated_on="fixture",
    )
    props = registry["features"][0]["properties"]
    assert props["source_area_literal"] is True
    assert props["area_km2"] is None
    assert props["area_admission_status"] == "invalid_type"
    assert props["sampling_area_screen"] == "mapped_area_unresolved"
    assert json.loads(path.read_text()) == raw


def test_source_tokens_refuse_underflow_and_keep_true_zero(tmp_path):
    import json

    from bijux_pollenomics.analysis.fieldwork.candidate_registry import (
        build_sweden_lake_candidate_registry,
    )
    from bijux_pollenomics.analysis.fieldwork.evidence_richness.inputs import (
        _load_sweden_svar_lakes,
    )

    raw = """{"type":"FeatureCollection","features":[{"type":"Feature","geometry":{"type":"Point","coordinates":[13,57]},"properties":{"country":"SE","sjoid":"under","name":"Under","area_km2":1e-999,"area_unit":"km2"}},{"type":"Feature","geometry":{"type":"Point","coordinates":[14,57]},"properties":{"country":"SE","sjoid":"zero","name":"Zero","area_km2":0.0,"area_unit":"km2"}}]}"""
    path = tmp_path / "source.json"
    path.write_text(raw)
    registry, _ = build_sweden_lake_candidate_registry(
        svar_geojson_path=path,
        pollen_geojson_paths=[],
        named_targets=["Under", "Zero"],
        generated_on="fixture",
    )
    properties = {
        row["properties"]["name"]: row["properties"] for row in registry["features"]
    }
    assert properties["Under"]["area_km2"] is None
    assert properties["Under"]["source_area_literal"] == "1e-999"
    assert properties["Under"]["area_admission_status"] == "underflow"
    assert properties["Zero"]["area_km2"] == 0.0
    assert properties["Zero"]["source_area_literal"] == "0.0"
    lakes = {row.lake_name: row for row in _load_sweden_svar_lakes(path)}
    assert lakes["Under"].lake_area_km2 is None
    assert lakes["Under"].lake_area_status == "underflow"
    assert lakes["Zero"].lake_area_km2 == 0.0
    assert json.loads(path.read_text())["type"] == "FeatureCollection"
    assert path.read_text() == raw


def test_svar_loader_and_candidate_scoring_keep_nonfinite_area_unresolved(tmp_path):
    from collections import Counter

    from bijux_pollenomics.analysis.fieldwork.evidence_richness.candidates.registry import (
        _derive_svar_lake_candidates,
    )
    from bijux_pollenomics.analysis.fieldwork.evidence_richness.inputs import (
        _load_sweden_svar_lakes,
    )
    from bijux_pollenomics.analysis.fieldwork.evidence_richness.models import (
        _PointEvidence,
    )

    raw = b"""{"type":"FeatureCollection","features":[
      {"type":"Feature","geometry":{"type":"Point","coordinates":[13,57]},"properties":{"country":"SE","sjoid":"1","name":"Alpha","area_km2":1e999,"area_unit":"km2"}},
      {"type":"Feature","geometry":{"type":"Point","coordinates":[13,57]},"properties":{"country":"SE","sjoid":"2","name":"Beta","area_km2":0,"area_unit":"km2"}},
      {"type":"Feature","geometry":{"type":"Point","coordinates":[true,57]},"properties":{"country":"SE","sjoid":"3","name":"Invalid","area_km2":1,"area_unit":"km2"}}
    ]}"""
    source = tmp_path / "svar.json"
    source.write_bytes(raw)
    refusals = Counter()
    lakes = _load_sweden_svar_lakes(source, coordinate_refusals=refusals)
    assert refusals == {"non_numeric_coordinate": 1}
    assert [
        (lake.lake_name, lake.lake_area_km2, lake.lake_area_status) for lake in lakes
    ] == [("Alpha", None, "non_finite"), ("Beta", 0.0, "unit_declared")]
    candidates = _derive_svar_lake_candidates(
        lakes,
        pollen_points=(),
        neotoma_position_notes={},
        human_points=(_PointEvidence(latitude=57.0, longitude=13.0),),
    )
    by_name = {candidate.lake_name: candidate for candidate in candidates}
    assert by_name["Alpha"].lake_area_km2 is None
    assert by_name["Alpha"].lake_sampling_fit == 0
    assert "mapped_area_non_finite" in by_name["Alpha"].lake_sampling_notes
    assert by_name["Beta"].lake_area_km2 == 0.0
    assert source.read_bytes() == raw


@pytest.mark.parametrize(
    ("geometry", "expected"),
    [
        ({"type": "Point", "coordinates": [373, 57]}, "longitude_out_of_range"),
        ({"type": "Point", "coordinates": [10**400, 57]}, "longitude_out_of_range"),
        ({"type": "Point", "coordinates": [True, 57]}, "non_numeric_coordinate"),
        ({"type": "Point", "coordinates": [180, -90]}, None),
        (
            {
                "type": "Polygon",
                "coordinates": [[[13, 57], [373, 57], [13, 58], [13, 57]]],
            },
            "longitude_out_of_range",
        ),
    ],
)
def test_every_source_geometry_position_is_qualified(geometry, expected) -> None:
    from bijux_pollenomics.analysis.fieldwork.source_qualification import (
        geometry_coordinate_refusal,
    )

    assert geometry_coordinate_refusal(geometry) == expected


def test_invalid_source_geometry_withholds_nearest_pollen(tmp_path):
    import json

    from bijux_pollenomics.analysis.fieldwork.candidate_registry import (
        build_sweden_lake_candidate_registry,
    )

    raw = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [373, 57]},
                "properties": {"sjoid": "invalid", "name": "Invalid"},
            },
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [13, 57]},
                "properties": {"sjoid": "valid", "name": "Valid"},
            },
        ],
    }
    pollen = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [13, 57]},
                "properties": {"country": "Sweden", "record_id": "p1"},
            }
        ],
    }
    (tmp_path / "source.json").write_text(json.dumps(raw))
    (tmp_path / "pollen.json").write_text(json.dumps(pollen))
    registry, review = build_sweden_lake_candidate_registry(
        svar_geojson_path=tmp_path / "source.json",
        pollen_geojson_paths=[tmp_path / "pollen.json"],
        named_targets=[],
        generated_on="fixture",
    )
    assert registry["features"] == []
    assert review["owner_reconciliation"]["source_coordinate_refusal_counts"] == {
        "longitude_out_of_range": 1
    }
    assert review["owner_reconciliation"]["unresolved_pollen_count"] == 1


def test_screened_out_boolean_geometry_still_blocks_matching(tmp_path):
    import json

    from bijux_pollenomics.analysis.fieldwork.candidate_registry import (
        build_sweden_lake_candidate_registry,
    )

    raw = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [True, 57]},
                "properties": {"sjoid": "invalid", "name": "Invalid"},
            },
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [13, 57]},
                "properties": {"sjoid": "valid", "name": "Valid"},
            },
        ],
    }
    pollen = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [13, 57]},
                "properties": {"country": "Sweden", "record_id": "p1"},
            }
        ],
    }
    (tmp_path / "source.json").write_text(json.dumps(raw))
    (tmp_path / "pollen.json").write_text(json.dumps(pollen))
    registry, review = build_sweden_lake_candidate_registry(
        svar_geojson_path=tmp_path / "source.json",
        pollen_geojson_paths=[tmp_path / "pollen.json"],
        named_targets=[],
        generated_on="fixture",
    )
    assert registry["features"] == []
    assert review["owner_reconciliation"]["source_coordinate_refusal_counts"] == {
        "non_numeric_coordinate": 1
    }
    assert review["owner_reconciliation"]["unresolved_pollen_count"] == 1


def test_invalid_nested_vertex_cannot_pass_via_a_valid_representative(tmp_path):
    import json

    from bijux_pollenomics.analysis.fieldwork.candidate_registry import (
        build_sweden_lake_candidate_registry,
    )
    from bijux_pollenomics.analysis.fieldwork.evidence_richness.inputs import (
        _load_sweden_svar_lakes,
    )

    raw = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[13, 57], [373, 57], [13.02, 57.02], [13, 57]]],
                },
                "properties": {"country": "SE", "sjoid": "invalid", "name": "Invalid"},
            }
        ],
    }
    path = tmp_path / "source.json"
    path.write_text(json.dumps(raw))
    registry, review = build_sweden_lake_candidate_registry(
        svar_geojson_path=path,
        pollen_geojson_paths=[],
        named_targets=["Invalid"],
        generated_on="fixture",
    )
    assert registry["features"] == []
    assert review["owner_reconciliation"]["source_coordinate_refusal_counts"] == {
        "longitude_out_of_range": 1
    }
    assert _load_sweden_svar_lakes(path) == ()


def test_missing_properties_do_not_hide_invalid_source_geometry(tmp_path):
    import json

    from bijux_pollenomics.analysis.fieldwork.candidate_registry import (
        build_sweden_lake_candidate_registry,
    )

    raw = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [373, 57]},
                "properties": None,
            },
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [13, 57]},
                "properties": {"sjoid": "valid", "name": "Valid"},
            },
        ],
    }
    pollen = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [13, 57]},
                "properties": {"country": "Sweden", "record_id": "p1"},
            }
        ],
    }
    (tmp_path / "source.json").write_text(json.dumps(raw))
    (tmp_path / "pollen.json").write_text(json.dumps(pollen))
    registry, review = build_sweden_lake_candidate_registry(
        svar_geojson_path=tmp_path / "source.json",
        pollen_geojson_paths=[tmp_path / "pollen.json"],
        named_targets=[],
        generated_on="fixture",
    )
    assert registry["features"] == []
    assert review["owner_reconciliation"]["source_coordinate_refusal_counts"] == {
        "longitude_out_of_range": 1
    }
    assert review["owner_reconciliation"]["unresolved_pollen_count"] == 1


def test_missing_properties_with_valid_point_is_a_matching_blocker(tmp_path):
    import json

    from bijux_pollenomics.analysis.fieldwork.candidate_registry import (
        build_sweden_lake_candidate_registry,
    )

    raw = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [13, 57]},
                "properties": None,
            },
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [13.01, 57]},
                "properties": {"sjoid": "valid", "name": "Valid"},
            },
        ],
    }
    pollen = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [13, 57]},
                "properties": {"country": "Sweden", "record_id": "p1"},
            }
        ],
    }
    (tmp_path / "source.json").write_text(json.dumps(raw))
    (tmp_path / "pollen.json").write_text(json.dumps(pollen))
    registry, review = build_sweden_lake_candidate_registry(
        svar_geojson_path=tmp_path / "source.json",
        pollen_geojson_paths=[tmp_path / "pollen.json"],
        named_targets=[],
        generated_on="fixture",
    )
    assert registry["features"] == []
    assert review["owner_reconciliation"]["unresolved_pollen_count"] == 1
    assert review["owner_reconciliation"]["source_coordinate_refusal_counts"] == {}


def test_pollen_readers_account_for_unselected_source_records(tmp_path):
    from collections import Counter
    import json

    from bijux_pollenomics.analysis.fieldwork.candidate_registry import (
        _load_pollen_points,
    )
    from bijux_pollenomics.analysis.fieldwork.evidence_richness.inputs import (
        _load_sweden_context_points,
    )

    point = {"type": "Point", "coordinates": [13, 57]}
    features = [
        None,
        {"geometry": point, "properties": None},
        {"geometry": point, "properties": {}},
        {"geometry": point, "properties": {"country": 123}},
        {"geometry": point, "properties": {"country": "Denmark"}},
        {"geometry": point, "properties": {"country": "Sweden"}},
    ]
    source = tmp_path / "pollen.json"
    raw = json.dumps({"features": features}).encode()
    source.write_bytes(raw)
    compact, review = _load_pollen_points([source])
    inventory = Counter()
    full = _load_sweden_context_points(
        source, country="Sweden", source_inventory=inventory
    )
    assert len(compact) == len(full) == 1
    assert (
        review["source_inventory_counts"]
        == dict(inventory)
        == {
            "source_feature_not_object": 1,
            "source_properties_unavailable": 1,
            "source_country_unavailable": 2,
            "source_country_not_selected": 1,
        }
    )
    assert source.read_bytes() == raw
