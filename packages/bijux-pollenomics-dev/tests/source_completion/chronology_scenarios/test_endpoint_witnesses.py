"""Endpoint changes retain complete source-model assignment witnesses."""

from copy import deepcopy

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.chronology_scenarios.endpoint_witnesses import (
    endpoint_witnesses,
)


def test_missing_endpoints_are_traced_to_whole_model_rosters_without_preference() -> (
    None
):
    owner = {"dataset_id": "d", "site_id": "s", "collection_unit_id": "u"}
    decisions = [
        {
            **owner,
            "chronology_id": model,
            "status": "conditional_unreviewed_source_model",
            "source_sample_count": 2,
        }
        for model in ("m1", "m2")
    ]

    def row(model: str, sample: str, window: int | None) -> dict:
        return {
            **owner,
            "chronology_id": model,
            "sample_id": sample,
            "chronology_claim_ids": [model + sample],
            "source_age_value": 50 if window == 0 else 150 if window == 1 else None,
            "source_age_type": "Calendar years BP",
            "window": window,
            "status": "source_point_window"
            if window is not None
            else "source_point_unavailable_or_outside_windows",
        }

    members = [
        row("m1", "a", 0),
        row("m1", "b", 1),
        row("m2", "a", None),
        row("m2", "b", 1),
    ]
    witness = endpoint_witnesses(decisions, members)
    younger = next(
        row for row in witness["transitions"] if row["endpoint"] == "younger"
    )
    assert younger["status"] == "support_only_first"
    assert (
        younger["first_supporting_samples"] == ["a"]
        and younger["second_supporting_samples"] == []
    )
    assert younger["selection"] == "unresolved"
    second = next(
        row
        for row in witness["profiles"]
        if row["endpoint"] == "younger" and row["chronology_id"] == "m2"
    )
    assert second["status"] == "no_comparable_source_point"
    assert len(second["membership_witnesses"]) == 2
    assert (
        endpoint_witnesses(list(reversed(decisions)), list(reversed(members)))
        == witness
    )
    with pytest.raises(ValueError, match="sample roster differs"):
        endpoint_witnesses(decisions, members[:-1])
    foreign = deepcopy(members)
    foreign[0]["collection_unit_id"] = "other"
    with pytest.raises(ValueError, match="different native owner"):
        endpoint_witnesses(decisions, foreign)
    inconsistent = deepcopy(members)
    inconsistent[0]["window"] = None
    with pytest.raises(ValueError, match="membership is inconsistent"):
        endpoint_witnesses(decisions, inconsistent)
    with pytest.raises(ValueError, match="profile differs"):
        endpoint_witnesses(
            decisions,
            members,
            [
                {
                    "dataset_id": "d",
                    "site_id": "s",
                    "chronology_id": "m1",
                    "younger_sample_ids": [],
                    "older_sample_ids": ["b"],
                }
            ],
        )


def test_withheld_model_is_not_mistaken_for_no_source_point() -> None:
    owner = {"dataset_id": "d", "site_id": "s", "collection_unit_id": "u"}
    models = [
        {
            **owner,
            "chronology_id": "m1",
            "status": "ambiguous_source_model",
            "source_sample_count": 1,
        },
        {
            **owner,
            "chronology_id": "m2",
            "status": "conditional_unreviewed_source_model",
            "source_sample_count": 1,
        },
    ]
    rows = [
        {
            **owner,
            "chronology_id": model,
            "sample_id": "a",
            "chronology_claim_ids": [model],
            "source_age_value": None,
            "source_age_type": None,
            "window": None,
            "status": "duplicate_source_model_or_age",
        }
        for model in ("m1", "m2")
    ]
    result = endpoint_witnesses(models, rows)
    assert all(row["status"] == "comparison_withheld" for row in result["transitions"])
    assert all(
        row["supporting_sample_ids"] is None
        for row in result["profiles"]
        if row["chronology_id"] == "m1"
    )
