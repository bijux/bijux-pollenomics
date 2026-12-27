"""Keep profile support and unresolved source dependence distinct."""

from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.neotoma.dating_control_consequences import (
    distinct_documented_measurements,
    profile_consequences,
)
from bijux_pollenomics_dev.source_completion.neotoma.dating_control_graph import (
    build_occurrence_graph,
)


def test_model_source_links_and_conditional_windows() -> None:
    model: dict[str, Any] = {
        "dataset_id": 1,
        "site_id": 2,
        "collection_unit_id": 3,
        "model_occurrence": "a",
        "native_model_id": 4,
        "model_identity_status": "reported",
        "control_field_status": "reported",
    }
    graph = {
        "models": [model, {**model, "model_occurrence": "b", "native_model_id": 5}],
        "controls": [{"control_occurrence": "c", "model_occurrence": "a"}],
        "assay_links": [
            {
                "native_assay_id": 8,
                "status": "shared_native_assay_identifier",
                "control_occurrences": ["c"],
            }
        ],
    }
    row = {
        "native_dataset_id": 1,
        "native_collection_unit_id": 3,
        "reference_chronology_id": 4,
        "alternative_chronology_id": 5,
        "window_index": 0,
        "younger_cal_bp": 0,
        "older_cal_bp_exclusive": 100,
        "status": "reference_only",
        "reference_samples": 1,
        "alternative_samples": 0,
        "shared_sample_count": 0,
    }
    out = profile_consequences(graph, {"window_rows": [row]})
    assert out[0]["shared_assay_ids"] == [8]
    assert (
        out[0]["retained_profile_support"][0]["windows"][0]["alternative_samples"] == 0
    )
    assert out[0]["independent_confirmation"] == "not_established"
    assert out[1]["shared_assay_ids"] == []
    foreign = {**row, "native_collection_unit_id": 30}
    assert (
        profile_consequences(graph, {"window_rows": [foreign]})[0][
            "retained_profile_status"
        ]
        == "unavailable"
    )
    with pytest.raises(ValueError, match="repeated"):
        profile_consequences(graph, {"window_rows": [row, row]})
    with pytest.raises(ValueError, match="positive native ID"):
        profile_consequences(
            graph, {"window_rows": [{**row, "native_dataset_id": True}]}
        )


def test_missing_profile_and_foreign_occurrence_are_not_silent() -> None:
    model = {
        "dataset_id": 1,
        "site_id": 2,
        "collection_unit_id": 3,
        "model_occurrence": "a",
        "native_model_id": None,
        "model_identity_status": "unresolved",
        "control_field_status": "missing",
    }
    graph = {"models": [model], "controls": [], "assay_links": []}
    assert (
        profile_consequences(graph, {"window_rows": []})[0]["retained_profile_status"]
        == "unavailable"
    )
    graph["assay_links"] = [
        {
            "native_assay_id": 8,
            "status": "unresolved_source_identity",
            "control_occurrences": ["missing"],
        }
    ]
    with pytest.raises(ValueError, match="lacks its source occurrence"):
        profile_consequences(graph, {"window_rows": []})


def test_documented_measurements_require_more_than_distinct_ids() -> None:
    def control(identity: int, lab: str, age: int, depth: int) -> dict[str, Any]:
        return {
            "chroncontrolid": identity,
            "depth": depth,
            "geochron": {
                "geochronid": identity,
                "labnumber": lab,
                "geochronage": age,
                "geochrontype": "Carbon-14",
                "geochronmaterialdated": "plant",
            },
        }

    first, second = control(1, "LAB-1", 100, 10), control(2, "LAB-2", 200, 20)

    def graph(rows: list[dict[str, Any]]) -> dict[str, Any]:
        return build_occurrence_graph(
            {
                1: {
                    "site_id": 2,
                    "collection_unit_id": 3,
                    "dataset_id": 1,
                    "chronologies": {
                        "present": True,
                        "value": [
                            {"chronology": {"chronologyid": 4, "chroncontrols": rows}}
                        ],
                    },
                }
            }
        )

    witness = distinct_documented_measurements(graph([first, second]))
    assert witness[0]["native_assay_ids"] == [1, 2]
    assert witness[0]["material_or_calibration_independence"] == "not_established"
    second["geochron"]["labnumber"] = "LAB-1"
    assert distinct_documented_measurements(graph([first, second])) == []
    second["geochron"]["labnumber"] = "LAB-2"
    repeated = control(3, "LAB-1", 100, 11)
    repeated["geochron"]["geochronid"] = 1
    assert distinct_documented_measurements(graph([first, second, repeated])) == []
