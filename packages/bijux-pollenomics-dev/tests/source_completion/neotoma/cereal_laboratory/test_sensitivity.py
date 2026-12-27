"""Endpoint disputes remain on their source owner and selected model."""

from copy import deepcopy
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.neotoma.cereal_laboratory.sensitivity import (
    endpoint_sensitivity,
)


def fixture() -> tuple[dict[str, Any], dict[str, Any]]:
    source = {
        "site_id": "s",
        "dataset_id": "d",
        "collection_unit_id": "u",
        "sample_id": "p",
        "country_code": "SE",
        "observation_id": "o",
        "historical_lookup": "Secale",
    }
    inventory = {"single_grain_source_leads": [source]}
    witness = {
        **source,
        "chronology_id": "c",
        "chronology_claim_id": "claim",
        "window": 0,
        "historical_count": 1,
        "historical_lookup": "Secale",
        "positive_direct_witness": True,
    }
    younger = {"window": 0, "sample_ids": ["p"], "positive_observation_ids": ["o"]}
    older = {"window": 1, "sample_ids": ["q"], "positive_observation_ids": []}
    return inventory, {
        "window_witnesses": [witness],
        "pairs": [
            {
                "site_id": "s",
                "dataset_id": "d",
                "chronology_id": "c",
                "younger": younger,
                "older": older,
            }
        ],
    }


def test_single_source_witness_has_conditional_not_ecological_outcome() -> None:
    inventory, endpoints = fixture()
    result = endpoint_sensitivity(inventory, endpoints)
    rows = result["witnesses"]
    assert len(rows) == 1
    assert (
        rows[0]["chronology_claim_id"] == "claim" and rows[0]["observation_id"] == "o"
    )
    assert rows[0]["unresolved_identification_scenario"].startswith(
        "no_remaining_positive_direct"
    )
    assert rows[0]["interpretation"].endswith(
        "not_ecological_absence_or_proof_of_error"
    )
    assert (
        result["lead_dispositions"][0]["endpoint_disposition"]
        == "single_record_endpoint_sensitivity"
    )


def test_other_leads_retain_explicit_nonzero_dispositions() -> None:
    inventory, endpoints = fixture()
    endpoints["pairs"][0]["younger"]["positive_observation_ids"].append("another")
    result = endpoint_sensitivity(inventory, endpoints)
    assert not result["witnesses"]
    assert (
        result["lead_dispositions"][0]["endpoint_disposition"]
        == "paired_endpoint_has_additional_direct_records"
    )
    endpoints["pairs"] = []
    assert (
        endpoint_sensitivity(inventory, endpoints)["lead_dispositions"][0][
            "endpoint_disposition"
        ]
        == "no_paired_endpoint_for_source_model_window"
    )
    endpoints["window_witnesses"] = []
    assert (
        endpoint_sensitivity(inventory, endpoints)["lead_dispositions"][0][
            "endpoint_disposition"
        ]
        == "no_eligible_source_model_window_witness"
    )
    inventory["single_grain_source_leads"][0]["historical_lookup"] = "unmatched"
    assert (
        endpoint_sensitivity(inventory, endpoints)["lead_dispositions"][0][
            "endpoint_disposition"
        ]
        == "unmapped_lookup_not_a_direct_endpoint"
    )


def test_swapped_owners_or_model_and_duplicate_witness_refuse() -> None:
    inventory, endpoints = fixture()
    foreign = deepcopy(endpoints)
    foreign["window_witnesses"][0]["historical_count"] = True
    with pytest.raises(ValueError, match="differs from its count or age owner"):
        endpoint_sensitivity(inventory, foreign)
    foreign = deepcopy(endpoints)
    foreign["window_witnesses"][0]["historical_lookup"] = "Cerealia-t"
    with pytest.raises(ValueError, match="differs from its count or age owner"):
        endpoint_sensitivity(inventory, foreign)
    foreign = deepcopy(endpoints)
    foreign["window_witnesses"][0]["sample_id"] = "other"
    with pytest.raises(ValueError, match="differs from its count or age owner"):
        endpoint_sensitivity(inventory, foreign)
    foreign = deepcopy(endpoints)
    foreign["window_witnesses"][0]["chronology_id"] = "other"
    with pytest.raises(ValueError, match="exact source-model witness"):
        endpoint_sensitivity(inventory, foreign)
    foreign = deepcopy(endpoints)
    foreign["window_witnesses"].append(deepcopy(foreign["window_witnesses"][0]))
    with pytest.raises(ValueError, match="witness is repeated"):
        endpoint_sensitivity(inventory, foreign)
