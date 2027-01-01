"""Tests for source-coordinate handling in the Nordic pollen study."""

import hashlib
import json
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.nordic_direct_pollen import (
    _is_direct_pollen_count,
    _prepared_relational_file_pins,
    _screened_age_selection,
    _select_comparable_age,
    _site_coordinate,
)


def test_point_geometry_preserves_source_coordinate() -> None:
    coordinate = _site_coordinate(
        json.dumps({"type": "Point", "coordinates": [24.5, 64.25]})
    )

    assert coordinate.longitude == pytest.approx(24.5)
    assert coordinate.latitude == pytest.approx(64.25)


def test_polygon_geometry_uses_area_centroid() -> None:
    coordinate = _site_coordinate(
        json.dumps(
            {
                "type": "Polygon",
                "coordinates": [
                    [
                        [10.0, 60.0],
                        [12.0, 60.0],
                        [12.0, 62.0],
                        [10.0, 62.0],
                        [10.0, 60.0],
                    ]
                ],
            }
        )
    )

    assert coordinate.longitude == pytest.approx(11.0)
    assert coordinate.latitude == pytest.approx(61.0)


@pytest.mark.parametrize(("longitude", "latitude"), [(0.0, 0.0), (14.0, 57.0)])
def test_small_footprint_centroid_is_translation_stable(
    longitude: float, latitude: float
) -> None:
    size = 0.00001

    def square(x: float, y: float, width: float) -> list[list[float]]:
        return [
            [x, y],
            [x + width, y],
            [x + width, y + width],
            [x, y + width],
            [x, y],
        ]

    rectangle = _site_coordinate(
        json.dumps(
            {"type": "Polygon", "coordinates": [square(longitude, latitude, size)]}
        )
    )
    assert rectangle.longitude == pytest.approx(longitude + size / 2, abs=1e-12)
    assert rectangle.latitude == pytest.approx(latitude + size / 2, abs=1e-12)

    footprint = _site_coordinate(
        json.dumps(
            {
                "type": "MultiPolygon",
                "coordinates": [
                    [
                        square(longitude, latitude, 4 * size),
                        square(longitude + size, latitude + size, size),
                    ],
                    [square(longitude + 6 * size, latitude, 2 * size)],
                ],
            }
        )
    )
    assert footprint.longitude == pytest.approx(longitude + 58.5 * size / 19, abs=1e-12)
    assert footprint.latitude == pytest.approx(latitude + 34.5 * size / 19, abs=1e-12)


@pytest.mark.parametrize(
    "geometry",
    [
        {"type": "Polygon", "coordinates": []},
        {"type": "MultiPolygon", "coordinates": []},
        {
            "type": "MultiPolygon",
            "coordinates": [[[[0, 0], [1, 0], [0, 1]]], []],
        },
        {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [0, 1]], []]},
    ],
)
def test_empty_footprint_rings_are_refused(geometry: dict[str, object]) -> None:
    with pytest.raises(ValueError, match="polygon"):
        _site_coordinate(json.dumps(geometry))


@pytest.mark.parametrize(
    ("kind", "rings"),
    [
        (
            "Polygon",
            [
                [[0, 0], [2, 0], [2, 2], [0, 2], [0, 0]],
                [[10, 10], [11, 10], [11, 11], [10, 11], [10, 10]],
            ],
        ),
        (
            "Polygon",
            [
                [[0, 0], [2, 0], [2, 2], [0, 2], [0, 0]],
                [[1, 1], [3, 1], [3, 3], [1, 3], [1, 1]],
            ],
        ),
        ("Polygon", [[[0, 0], [2, 2], [0, 2], [2, 0], [0, 0]]]),
        ("Polygon", [[[0, 0], [2, 0], [2, 2], [0, 2]]]),
        (
            "MultiPolygon",
            [
                [[[0, 0], [2, 0], [2, 2], [0, 2], [0, 0]]],
                [[[1, 1], [3, 1], [3, 3], [1, 3], [1, 1]]],
            ],
        ),
    ],
)
def test_donor_coordinate_refuses_unsupported_topology(
    kind: str, rings: list[object]
) -> None:
    with pytest.raises(ValueError, match="polygon"):
        _site_coordinate(json.dumps({"type": kind, "coordinates": rings}))


@pytest.mark.parametrize("east", [-179, 181])
def test_antimeridian_encodings_are_outside_the_donor_chart(east: int) -> None:
    ring = [[179, 55], [east, 55], [east, 56], [179, 56], [179, 55]]
    with pytest.raises(ValueError, match="longitude"):
        _site_coordinate(json.dumps({"type": "Polygon", "coordinates": [ring]}))


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({}, True),
        ({"source_value": 1.0}, False),
        ({"source_unit": "percent"}, False),
        ({"source_element_type": "spore"}, False),
    ],
)
def test_direct_count_requires_literal_pollen_nisp_integer(
    changes: dict[str, object], expected: bool
) -> None:
    row: dict[str, object] = {
        "source_element": "pollen",
        "source_element_type": "pollen",
        "source_unit": "NISP",
        "unit_family": "count",
        "detection_status": "reported_value",
        "source_value": 1,
        "source_reported_name": "Alnus",
    }
    row.update(changes)

    assert _is_direct_pollen_count(row) is expected


def test_comparable_age_prefers_one_source_default_and_refuses_ambiguity() -> None:
    first = {
        "chronology_claim_id": "claim:1",
        "chronology_id": "source-default",
        "source_age_value": 200,
    }
    second = {
        "chronology_claim_id": "claim:2",
        "chronology_id": "alternative",
        "source_age_value": 260,
    }
    chronologies = {
        "source-default": {
            "source_is_default_assertion": True,
            "source_payload": {"chronology": {"isdefault": True}},
        },
        "alternative": {
            "source_is_default_assertion": False,
            "source_payload": {"chronology": {"isdefault": False}},
        },
    }
    assert _select_comparable_age([second, first], chronologies) == first
    assert _select_comparable_age([second], chronologies) == second
    chronologies["alternative"]["source_is_default_assertion"] = True
    chronologies["alternative"]["source_payload"] = {"chronology": {"isdefault": True}}
    assert _select_comparable_age([second, first], chronologies) is None


@pytest.mark.parametrize("native_flag", ["false", "true", 0, 1, None])
def test_competing_claims_refuse_unresolved_or_malformed_native_default(
    native_flag: object,
) -> None:
    claims = [
        {"chronology_claim_id": "claim:1", "chronology_id": "first"},
        {"chronology_claim_id": "claim:2", "chronology_id": "second"},
    ]
    chronologies = {
        "first": {
            "source_is_default_assertion": True,
            "source_payload": {"chronology": {"isdefault": True}},
        },
        "second": {
            "source_is_default_assertion": False,
            "source_payload": {"chronology": {"isdefault": native_flag}},
        },
    }
    assert _select_comparable_age(claims, chronologies) is None


def test_competing_claims_require_recorded_consistent_default_and_identity() -> None:
    first = {"chronology_claim_id": "claim:1", "chronology_id": "first"}
    second = {"chronology_claim_id": "claim:2", "chronology_id": "second"}
    chronologies = {
        "first": {
            "source_is_default_assertion": True,
            "source_payload": {"chronology": {"isdefault": True}},
        },
        "second": {
            "source_is_default_assertion": False,
            "source_payload": {"chronology": {"isdefault": False}},
        },
    }
    assert _select_comparable_age([first, second], chronologies) == first
    missing_id = {"chronology_id": "second"}
    assert _select_comparable_age([first, missing_id], chronologies) is None
    assert (
        _select_comparable_age(
            [first, dict(second, chronology_claim_id="claim:1")], chronologies
        )
        is None
    )
    assert (
        _select_comparable_age([first, second], {"first": chronologies["first"]})
        is None
    )
    chronologies["second"]["source_payload"] = {"chronology": {}}
    assert _select_comparable_age([first, second], chronologies) is None
    chronologies["second"]["source_payload"] = {"chronology": {"isdefault": True}}
    assert _select_comparable_age([first, second], chronologies) is None


def test_default_choice_refuses_false_only_and_malformed_single_claim() -> None:
    first = {"chronology_claim_id": "claim:1", "chronology_id": "first"}
    second = {"chronology_claim_id": "claim:2", "chronology_id": "second"}
    chronologies = {
        "first": {
            "source_is_default_assertion": False,
            "source_payload": {"chronology": {"isdefault": False}},
        },
        "second": {
            "source_is_default_assertion": False,
            "source_payload": {"chronology": {"isdefault": False}},
        },
    }
    assert _select_comparable_age([first, second], chronologies) is None
    assert _select_comparable_age([first], chronologies) == first
    chronologies["first"]["source_is_default_assertion"] = "false"
    assert _select_comparable_age([first], chronologies) is None


def test_screen_owned_age_selection_preserves_foreign_and_refusal_dispositions() -> (
    None
):
    first = {"chronology_claim_id": "claim:1", "chronology_id": "first"}
    foreign = {"chronology_claim_id": "claim:foreign", "chronology_id": "foreign"}
    model = {
        "first": {
            "source_is_default_assertion": True,
            "source_payload": {"chronology": {"isdefault": True}},
        }
    }
    selected, refusal, nonowned = _screened_age_selection(
        "sample:1", [foreign, first], ["claim:1"], model, frozenset()
    )
    assert selected == first and refusal is None and nonowned == ["claim:foreign"]
    selected, refusal, _ = _screened_age_selection(
        "sample:1",
        [first, {"chronology_id": "foreign"}],
        ["claim:1"],
        model,
        frozenset(),
    )
    assert selected is None
    assert refusal == {
        "sample_id": "sample:1",
        "reason": "missing_or_duplicate_chronology_claim_identity",
        "claim_ids": ["claim:1"],
        "unidentified_claim_count": 1,
    }
    selected, refusal, _ = _screened_age_selection(
        "sample:1", [first], ["claim:1"], model, frozenset({"first"})
    )
    assert selected is None and refusal is not None
    assert refusal["reason"] == "conflicting_source_chronology_model"
    model["first"]["source_payload"] = {"chronology": {"isdefault": "false"}}
    selected, refusal, _ = _screened_age_selection(
        "sample:1", [first], ["claim:1"], model, frozenset()
    )
    assert selected is None and refusal is not None
    assert refusal["reason"] == "malformed_source_chronology_default"
    with pytest.raises(ValueError, match="Screen-owned"):
        _screened_age_selection("sample:1", [first], ["missing"], model, frozenset())


def test_prepared_scoring_requires_chronology_and_conflict_source_pins(
    tmp_path: Path,
) -> None:
    names = ("samples", "age_claims", "observations", "chronologies", "conflicts")
    pins = {}
    for name in names:
        path = tmp_path / f"{name}.json"
        path.write_bytes(name.encode())
        pins[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    manifest = {
        "surfaces": {name: {"parts": [{"path": f"{name}.json"}]} for name in names}
    }
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest))
    pins["manifest.json"] = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
    assert _prepared_relational_file_pins(tmp_path, pins) == pins
    for name in ("chronologies", "conflicts"):
        incomplete = dict(pins)
        incomplete.pop(f"{name}.json")
        with pytest.raises(ValueError, match="omit a scoring surface"):
            _prepared_relational_file_pins(tmp_path, incomplete)
