"""Controls for source-bound counting protocol inventories."""

from copy import deepcopy
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.neotoma.counting_protocols.inventory import (
    build_inventory,
)


def product() -> dict[str, Any]:
    return {
        "source_use": {"purpose": "swedish-counting-protocol-review"},
        "counts": {"datasets": 2, "samples": 2},
        "denominator_constraints": [
            {
                "dataset_id": "neotoma:dataset:1",
                "site_id": "neotoma:site:1",
                "collection_unit_id": "neotoma:collection-unit:1",
                "country_code": "SE",
                "metadata_use_status": "permitted",
                "source_notes": "A count was back-calculated to 200.",
                "source_backcalculation_sum": 200,
                "source_backcalculation_scope": "assumed_not_measured",
            },
            {
                "dataset_id": "neotoma:dataset:2",
                "site_id": "neotoma:site:2",
                "collection_unit_id": "neotoma:collection-unit:2",
                "country_code": "SE",
                "metadata_use_status": "unresolved",
            },
        ],
        "samples": [
            {
                "sample_id": "neotoma:sample:1",
                "dataset_id": "neotoma:dataset:1",
                "site_id": "neotoma:site:1",
                "collection_unit_id": "neotoma:collection-unit:1",
                "country_code": "SE",
                "source_use_status": "permitted",
            },
            {
                "sample_id": "neotoma:sample:2",
                "dataset_id": "neotoma:dataset:2",
                "site_id": "neotoma:site:2",
                "collection_unit_id": "neotoma:collection-unit:2",
                "country_code": "SE",
                "source_use_status": "blocked",
            },
        ],
    }


def test_inventory_keeps_assumed_effort_separate_and_refuses_missing_authority() -> (
    None
):
    datasets, samples = build_inventory(product())
    assert datasets[0]["site_id"] == "neotoma:site:1"
    assert samples[0]["collection_unit_id"] == "neotoma:collection-unit:1"
    assert datasets[0]["backcalculation_sum"] == 200
    assert datasets[0]["observed_counting_effort"] is None
    assert datasets[0]["primary_stopping_rule"] == "unverified"
    assert datasets[1]["primary_stopping_rule"] == "source_use_unresolved"
    assert (
        samples[1]["endpoint_comparison"] == "withheld_unverified_protocol_and_cohort"
    )


def test_inventory_refuses_duplicate_missing_or_wrong_purpose() -> None:
    for change in ("purpose", "duplicate", "unowned", "wrong-site", "wrong-country"):
        value = deepcopy(product())
        if change == "purpose":
            value["source_use"]["purpose"] = "swedish-count-balance"
        elif change == "duplicate":
            value["samples"][1]["sample_id"] = value["samples"][0]["sample_id"]
        elif change == "unowned":
            value["samples"][1]["dataset_id"] = "neotoma:dataset:3"
        elif change == "wrong-site":
            value["samples"][1]["site_id"] = "neotoma:site:1"
        else:
            value["samples"][1]["country_code"] = "UNASSIGNED"
        with pytest.raises(ValueError):
            build_inventory(value)
