"""Unselected chronology alternatives and unavailable quantities cannot disappear."""

from copy import deepcopy
from dataclasses import replace
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.native_reference import (
    NativeReference,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.scenarios import (
    chronology_scenarios,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.source_preparation import (
    PreparedObservations,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use.neotoma_json import (
    decode_neotoma_source,
    native_json_text,
)

from .test_observed_workers import inputs


def prepared() -> PreparedObservations:
    _, frame = inputs()
    claims = [
        {
            "subject_id": "neotoma:sample:1000",
            "site_id": "neotoma:site:1",
            "collection_unit_id": "neotoma:collection-unit:10",
            "dataset_id": "neotoma:dataset:100",
            "country_code": "SE",
            "chronology_id": f"neotoma:chronology:10:{model}",
            "chronology_claim_id": f"native-claim:{model}",
            "source_payload": {
                "chronologyid": model,
                "age": age,
                "ageyounger": age - 1,
                "ageolder": age + 1,
                "agetype": "Calendar years BP",
            },
        }
        for model, age in ((7, 50), (8, 200))
    ]
    source = {
        "ages": {"neotoma:sample:1000": claims, "neotoma:sample:2000": []},
        "authorities": {"neotoma:dataset:100": {}},
        "refusals": {"neotoma:dataset:200": "source_count_use_refused"},
        "model_rosters": {
            "neotoma:dataset:100": {
                "site_id": 1,
                "collection_unit_id": 10,
                "dataset_id": 100,
                "chronologies": {
                    "present": True,
                    "value": [
                        {"chronology": {"chronologyid": 7}},
                        {"chronology": {"chronologyid": 8}},
                        {"chronology": {"chronologyid": 9}},
                    ],
                },
            },
        },
    }
    return PreparedObservations(
        frame,
        NativeReference("", "", "", (), (), (), (), ()),
        (),
        native_json_text(source).encode(),
        b"{}",
        (),
    )


def test_all_alternatives_and_empty_windows_remain_without_scientific_admission() -> (
    None
):
    result = chronology_scenarios(prepared())
    alternatives = result["chronology_alternatives"]
    assert [row["native_chronology_id"] for row in alternatives] == [7, 8, 9, None]
    assert len(result["profile_windows"]) == 4 * 25
    supported = [row for row in result["profile_windows"] if row["source_sample_ids"]]
    assert [(row["native_chronology_id"], row["window"]) for row in supported] == [
        (7, "0-100 BP"),
        (8, "100-350 BP"),
    ]
    assert all(row["window_duration"] is None for row in result["profile_windows"])
    assert all(
        set(row["quantity_status"]) == {"open_vegetation", "cereals"}
        for row in result["profile_windows"]
    )
    assert all(
        row["residual_value"] is None
        and row["residual_status"].startswith("not_defined")
        for row in result["profile_windows"]
    )
    assert alternatives[-1]["source_refusal"] == "source_count_use_refused"
    assert alternatives[-1]["chronology_use_status"] == "not_materialized"
    assert all(
        row["chronology_admission"] == "not_selected_or_scientifically_approved"
        for row in alternatives
    )


@pytest.mark.parametrize(
    "mutation",
    [
        "duplicate_claim",
        "foreign_owner",
        "foreign_sample",
        "foreign_model_owner",
        "boolean_model",
        "foreign_normalized_model",
    ],
)
def test_invalid_owner_or_aliased_header_cannot_join_the_scenario(
    mutation: str,
) -> None:
    original = prepared()
    source = decode_neotoma_source(original.chronology_bytes)
    if mutation == "duplicate_claim":
        source["ages"]["neotoma:sample:1000"].append(
            deepcopy(source["ages"]["neotoma:sample:1000"][0])
        )
    elif mutation == "foreign_owner":
        source["ages"]["neotoma:sample:1000"][0]["dataset_id"] = "neotoma:dataset:200"
    elif mutation == "foreign_sample":
        source["ages"]["foreign"] = []
    elif mutation == "foreign_model_owner":
        source["model_rosters"]["neotoma:dataset:100"]["site_id"] = 2
    elif mutation == "boolean_model":
        source["model_rosters"]["neotoma:dataset:100"]["chronologies"]["value"][0][
            "chronology"
        ]["chronologyid"] = True
    else:
        source["ages"]["neotoma:sample:1000"][0]["chronology_id"] = (
            "neotoma:chronology:20:7"
        )
    with pytest.raises(ValueError, match="foreign|invalid|repeated"):
        chronology_scenarios(
            replace(original, chronology_bytes=native_json_text(source).encode())
        )


def test_bound_only_outside_window_and_unreported_header_are_retained() -> None:
    original = prepared()
    source = decode_neotoma_source(original.chronology_bytes)
    claims: list[dict[str, Any]] = source["ages"]["neotoma:sample:1000"]
    claims[0]["source_payload"]["age"] = None
    claims[1]["source_payload"].update(age=12000, ageyounger=11999, ageolder=12001)
    source["model_rosters"]["neotoma:dataset:100"]["chronologies"]["value"] = []
    result = chronology_scenarios(
        replace(original, chronology_bytes=native_json_text(source).encode())
    )
    assert len(result["unassigned_claims"]) == 2
    assert all(not row["source_claim_ids"] for row in result["profile_windows"])
    assert (
        result["chronology_alternatives"][0]["model_header_status"]
        == "source_claim_model_with_unreported_header"
    )


def test_native_wrapper_contract_is_used_without_promoting_flat_test_shapes() -> None:
    original = prepared()
    result = chronology_scenarios(original)
    assert result["chronology_alternatives"][0]["model_header"]["chronologyid"] == 7
    source = decode_neotoma_source(original.chronology_bytes)
    source["model_rosters"]["neotoma:dataset:100"]["chronologies"]["value"][0] = {
        "chronologyid": 7
    }
    with pytest.raises(ValueError, match="model payload"):
        chronology_scenarios(
            replace(original, chronology_bytes=native_json_text(source).encode())
        )


def test_unidentified_native_headers_remain_distinct_without_inventing_model_ids() -> (
    None
):
    original = prepared()
    source = decode_neotoma_source(original.chronology_bytes)
    headers = source["model_rosters"]["neotoma:dataset:100"]["chronologies"]["value"]
    headers.extend(
        [
            {
                "chronology": {
                    "chronologyid": None,
                    "chronology": None,
                    "chroncontrols": [],
                }
            }
            for _ in range(2)
        ]
    )
    result = chronology_scenarios(
        replace(original, chronology_bytes=native_json_text(source).encode())
    )
    unidentified = [
        row
        for row in result["chronology_alternatives"]
        if row["source_header_occurrence_id"] is not None
    ]
    assert len(unidentified) == 2
    assert len({row["source_header_occurrence_id"] for row in unidentified}) == 2
    assert all(
        row["native_chronology_id"] is None and row["source_claim_count"] == 0
        for row in unidentified
    )
    assert all(
        row["model_header_status"] == "source_header_without_native_identifier"
        for row in unidentified
    )
