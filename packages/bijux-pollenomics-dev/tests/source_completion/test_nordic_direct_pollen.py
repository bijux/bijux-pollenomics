"""Tests for source-coordinate handling in the Nordic pollen study."""

import json

import pytest

from bijux_pollenomics_dev.source_completion.nordic_direct_pollen import (
    _is_direct_pollen_count,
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
