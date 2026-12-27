"""Keep absent requests and country ownership distinct from zero outcomes."""

from copy import deepcopy
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.temporal_pooling.eligibility import (
    inventory_unassessed_windows,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use.purposes import (
    TEMPORAL_POOLING,
)


def test_source_ledger_does_not_admit_or_zero_fill() -> None:
    counts: dict[str, Any] = {
        "source_snapshot_id": "retained",
        "source_use": {
            "purpose": TEMPORAL_POOLING,
            "permitted": ["d1", "d2"],
            "blocked": [],
        },
        "denominator_constraints": [
            {
                "dataset_id": "d1",
                "site_id": "site",
                "collection_unit_id": "u1",
                "country_code": "SE",
            },
            {
                "dataset_id": "d2",
                "site_id": "other",
                "collection_unit_id": "u2",
                "country_code": "UNASSIGNED",
            },
        ],
        "samples": [
            {
                "sample_id": "s1",
                "dataset_id": "d1",
                "site_id": "site",
                "collection_unit_id": "u1",
                "country_code": "SE",
            },
            {
                "sample_id": "s2",
                "dataset_id": "d2",
                "site_id": "other",
                "collection_unit_id": "u2",
                "country_code": "UNASSIGNED",
            },
        ],
    }
    ages = {
        "authorities": {
            "d1": {"purpose": TEMPORAL_POOLING},
            "d2": {"purpose": TEMPORAL_POOLING},
        },
        "refusals": {},
        "ages": {"s1": [], "s2": []},
    }
    result = inventory_unassessed_windows(counts, ages)
    assert (
        result["registered_sweden_samples"],
        result["other_or_unassigned_samples"],
    ) == (1, 1)
    assert len(result["windows"]) == 25
    assert all(row["numeric_result"] is None for row in result["windows"])
    duplicate = deepcopy(counts)
    duplicate["samples"].append(deepcopy(duplicate["samples"][0]))
    with pytest.raises(ValueError, match="duplicate"):
        inventory_unassessed_windows(duplicate, ages)
    wrong = deepcopy(counts)
    wrong["source_use"]["purpose"] = "unrelated"
    with pytest.raises(ValueError, match="own source-use"):
        inventory_unassessed_windows(wrong, ages)


def test_count_refusal_and_chronology_grant_remain_separate() -> None:
    counts: dict[str, Any] = {
        "source_snapshot_id": "retained",
        "source_use": {"purpose": TEMPORAL_POOLING, "permitted": [], "blocked": ["d1"]},
        "denominator_constraints": [
            {
                "dataset_id": "d1",
                "site_id": "site",
                "collection_unit_id": "u1",
                "country_code": "SE",
            }
        ],
        "samples": [
            {
                "sample_id": "s1",
                "dataset_id": "d1",
                "site_id": "site",
                "collection_unit_id": "u1",
                "country_code": "SE",
            }
        ],
    }
    ages = {
        "authorities": {"d1": {"purpose": TEMPORAL_POOLING}},
        "refusals": {},
        "ages": {"s1": []},
    }
    result = inventory_unassessed_windows(counts, ages)
    assert result["windows"][0]["count_authority_refused_datasets"] == ["d1"]
    assert result["windows"][0]["chronology_authority_refused_datasets"] == []
    assert result["windows"][0]["numeric_result"] is None


@pytest.mark.parametrize("point_present", [True, False])
def test_native_point_owners_are_counted_without_selecting_a_model(
    point_present: bool,
) -> None:
    sample = {
        "sample_id": "s1",
        "dataset_id": "d1",
        "site_id": "site",
        "collection_unit_id": "u1",
        "country_code": "SE",
        "pooling_status": "unresolved",
        "terrestrial_denominator_status": "unresolved",
    }
    claim = {
        "subject_id": "s1",
        "dataset_id": "d1",
        "site_id": "site",
        "collection_unit_id": "u1",
        "chronology_id": "m1",
        "chronology_claim_id": "claim1",
        "source_payload": {"agetype": "Calendar years BP", "age": 200},
    }
    counts = {
        "source_snapshot_id": "retained",
        "source_use": {"purpose": TEMPORAL_POOLING, "permitted": ["d1"], "blocked": []},
        "samples": [sample],
        "denominator_constraints": [
            {
                "dataset_id": "d1",
                "site_id": "site",
                "collection_unit_id": "u1",
                "country_code": "SE",
                "terrestrial_sum_status": "unresolved",
                "denominator_admission": "not_admitted",
            }
        ],
    }
    ages: dict[str, Any] = {
        "authorities": {"d1": {"purpose": TEMPORAL_POOLING}},
        "refusals": {},
        "ages": {
            "s1": [
                claim,
                {**claim, "chronology_id": "m2", "chronology_claim_id": "claim2"},
            ]
        },
    }
    bound_payload: dict[str, Any] = {
        "agetype": "Calendar years BP",
        "ageyounger": 100,
        "ageolder": 200,
    }
    if point_present:
        bound_payload["age"] = None
    bound = {
        **claim,
        "chronology_id": "m3",
        "chronology_claim_id": "claim3",
        "source_payload": bound_payload,
    }
    ages["ages"]["s1"].append(bound)
    before = deepcopy(bound)
    window = inventory_unassessed_windows(counts, ages)["windows"][1]
    assert window["conditional_source_point_samples"] == 1
    assert len(window["conditional_source_point_model_owners"]) == 2
    assert window["source_point_denominator_dispositions"] == {"unresolved": 1}
    assert window["numeric_result"] is None
    assert bound == before
    ages["ages"]["s1"][0]["dataset_id"] = "foreign"
    with pytest.raises(ValueError, match="sample owner"):
        inventory_unassessed_windows(counts, ages)
