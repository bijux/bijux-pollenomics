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
    rows = endpoint_sensitivity(inventory, endpoints)["witnesses"]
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
