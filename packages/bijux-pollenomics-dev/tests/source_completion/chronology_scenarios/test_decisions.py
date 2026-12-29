"""Preserve native chronology alternatives and explicit undated levels."""

from copy import deepcopy
from decimal import Decimal
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.chronology_scenarios.decisions import (
    source_decisions,
)


def fixture() -> tuple[
    list[dict[str, Any]], dict[str, list[dict[str, Any]]], dict[str, dict[str, Any]]
]:
    samples = [
        {
            "sample_id": f"neotoma:sample:{i}",
            "dataset_id": "neotoma:dataset:3",
            "site_id": "neotoma:site:1",
            "collection_unit_id": "neotoma:collection-unit:2",
            "country_code": "SE",
        }
        for i in (1, 2)
    ]

    def claim(
        identifier: str, model: int, point: int, kind: str = "Calendar years BP"
    ) -> dict[str, Any]:
        return {
            **samples[0],
            "chronology_claim_id": identifier,
            "subject_id": samples[0]["sample_id"],
            "chronology_id": f"neotoma:chronology:2:{model}",
            "source_payload": {"age": point, "agetype": kind},
        }

    ages = {
        samples[0]["sample_id"]: [claim("a", 9, 99), claim("b", 10, 100)],
        samples[1]["sample_id"]: [],
    }
    inventory = {
        "neotoma:dataset:3": {
            "dataset_id": 3,
            "site_id": 1,
            "collection_unit_id": 2,
            "chronologies": {
                "present": True,
                "value": [
                    {
                        "chronology": {
                            "chronologyid": i,
                            "chronology": {
                                "isdefault": i == 9,
                                "modelagetype": "Calendar years BP",
                                "notes": Decimal("1.25"),
                            },
                            "chroncontrols": [],
                        }
                    }
                    for i in (9, 10)
                ],
            },
        }
    }
    return samples, ages, inventory


def test_two_source_models_move_a_boundary_sample_but_do_not_select() -> None:
    samples, ages, inventory = fixture()
    result = source_decisions(samples, ages, inventory)
    membership = {
        (r["chronology_id"], r["sample_id"]): r for r in result["memberships"]
    }
    assert (
        membership[("neotoma:chronology:2:9", samples[0]["sample_id"])]["window"] == 0
    )
    assert (
        membership[("neotoma:chronology:2:10", samples[0]["sample_id"])]["window"] == 1
    )
    assert (
        membership[("neotoma:chronology:2:9", samples[1]["sample_id"])]["status"]
        == "no_source_age_for_model"
    )
    assert all(row["selection"] == "unresolved" for row in result["decisions"])
    changed = deepcopy(inventory)
    changed["neotoma:dataset:3"]["chronologies"]["value"].reverse()
    assert result == source_decisions(list(reversed(samples)), ages, changed)
    assert inventory["neotoma:dataset:3"]["chronologies"]["value"][0]["chronology"][
        "chronology"
    ]["notes"] == Decimal("1.25")


def test_raw_radiocarbon_cannot_become_a_calibrated_bin() -> None:
    samples, ages, inventory = fixture()
    ages[samples[0]["sample_id"]][0]["source_payload"]["agetype"] = (
        "Radiocarbon years BP"
    )
    result = source_decisions(samples, ages, inventory)
    row = next(
        r
        for r in result["memberships"]
        if r["chronology_id"].endswith(":9")
        and r["sample_id"] == samples[0]["sample_id"]
    )
    assert row["window"] is None
    assert row["status"] == "source_point_unavailable_or_outside_windows"


def test_duplicate_models_or_sample_claims_never_select_a_point() -> None:
    samples, ages, inventory = fixture()
    inventory["neotoma:dataset:3"]["chronologies"]["value"].append(
        deepcopy(inventory["neotoma:dataset:3"]["chronologies"]["value"][0])
    )
    result = source_decisions(samples, ages, inventory)
    assert (
        next(r for r in result["decisions"] if r["chronology_id"].endswith(":9"))[
            "status"
        ]
        == "duplicate_source_model_identifier"
    )
    assert (
        next(
            r
            for r in result["memberships"]
            if r["chronology_id"].endswith(":9")
            and r["sample_id"] == samples[0]["sample_id"]
        )["window"]
        is None
    )


def test_unidentified_model_and_foreign_owner_are_never_guessed() -> None:
    samples, ages, inventory = fixture()
    inventory["neotoma:dataset:3"]["chronologies"]["value"] = [
        {"chronology": {"chronologyid": None}}
    ]
    result = source_decisions(samples, ages, inventory)
    assert result["decisions"][0]["chronology_id"] is None
    assert result["decisions"][0]["source_sample_count"] == 2
    assert result["decisions"][0]["sample_point_windows"] is None
    assert len(result["unbound_age_claims"]) == 2
    ages[samples[0]["sample_id"]][0]["site_id"] = "neotoma:site:99"
    with pytest.raises(ValueError, match="owner"):
        source_decisions(samples, ages, inventory)


def test_refused_source_is_not_an_empty_native_age() -> None:
    samples, ages, inventory = fixture()
    reason = {"neotoma:dataset:3": "source_use_unavailable"}
    result = source_decisions(samples, {}, {}, age_refusals=reason)
    assert result["decisions"][0]["status"] == "source_age_use_refused"
    assert result["decisions"][0]["source_sample_count"] == 2
    assert result["memberships"] == []
    with pytest.raises(ValueError):
        source_decisions(samples, ages, inventory, age_refusals=reason)


def test_native_omitted_and_empty_age_states_remain_distinct() -> None:
    samples, ages, inventory = fixture()
    states = {
        samples[0]["sample_id"]: {
            "ages_present": True,
            "ages_null": False,
            "occurrences": 2,
        },
        samples[1]["sample_id"]: {
            "ages_present": False,
            "ages_null": False,
            "occurrences": 0,
        },
    }
    rows = source_decisions(samples, ages, inventory, age_field_states=states)[
        "memberships"
    ]
    assert (
        next(r for r in rows if r["sample_id"] == samples[1]["sample_id"])[
            "source_age_field_state"
        ]
        == "omitted"
    )
    states[samples[1]["sample_id"]]["ages_present"] = True
    rows = source_decisions(samples, ages, inventory, age_field_states=states)[
        "memberships"
    ]
    assert (
        next(r for r in rows if r["sample_id"] == samples[1]["sample_id"])[
            "source_age_field_state"
        ]
        == "empty_array"
    )
    states[samples[1]["sample_id"]]["ages_null"] = True
    rows = source_decisions(samples, ages, inventory, age_field_states=states)[
        "memberships"
    ]
    assert (
        next(r for r in rows if r["sample_id"] == samples[1]["sample_id"])[
            "source_age_field_state"
        ]
        == "null"
    )
    states[samples[0]["sample_id"]]["occurrences"] = 1
    with pytest.raises(ValueError, match="not reconciled"):
        source_decisions(samples, ages, inventory, age_field_states=states)


def test_comparable_point_after_last_window_is_explicit_overflow() -> None:
    samples, ages, inventory = fixture()
    ages[samples[0]["sample_id"]][0]["source_payload"]["age"] = 11700
    result = source_decisions(samples, ages, inventory)
    row = next(
        r
        for r in result["memberships"]
        if r["chronology_id"].endswith(":9")
        and r["sample_id"] == samples[0]["sample_id"]
    )
    assert row["window"] is None
    assert row["historical_point_slot"] == "at_or_above_11700_bp"
    assert row["source_comparability_status"] == "comparable"


def test_different_model_and_point_types_remain_visible_and_unreviewed() -> None:
    samples, ages, inventory = fixture()
    inventory["neotoma:dataset:3"]["chronologies"]["value"][0]["chronology"][
        "chronology"
    ]["modelagetype"] = "Radiocarbon years BP"
    result = source_decisions(samples, ages, inventory)
    row = next(
        r
        for r in result["memberships"]
        if r["chronology_id"].endswith(":9")
        and r["sample_id"] == samples[0]["sample_id"]
    )
    assert row["model_age_type_relation"] == "different_reported_types_unresolved"
    assert row["historical_point_slot"] == 0
    assert (
        next(r for r in result["decisions"] if r["chronology_id"].endswith(":9"))[
            "selection"
        ]
        == "unresolved"
    )


def test_unit_reference_and_per_model_default_are_distinct() -> None:
    samples, ages, inventory = fixture()
    source = inventory["neotoma:dataset:3"]
    source["collection_unit_default_chronology"] = {"present": True, "value": 9}
    source["chronologies"]["value"][1]["chronology"]["chronology"]["isdefault"] = True
    rows = source_decisions(samples, ages, inventory)["decisions"]
    selected = {row["chronology_id"]: row for row in rows}
    assert (
        selected["neotoma:chronology:2:9"]["selected_by_collection_unit_reference"]
        is True
    )
    assert (
        selected["neotoma:chronology:2:10"]["selected_by_collection_unit_reference"]
        is False
    )
    assert selected["neotoma:chronology:2:10"]["source_default"] is True
    source["collection_unit_default_chronology"]["value"] = True
    assert all(
        row["selected_by_collection_unit_reference"] is None
        for row in source_decisions(samples, ages, inventory)["decisions"]
    )
    source["collection_unit_default_chronology"]["value"] = 999
    assert all(
        row["collection_unit_reference_status"] == "unmatched_source_reference"
        for row in source_decisions(samples, ages, inventory)["decisions"]
    )


def test_conflicting_unit_references_across_datasets_are_unresolved() -> None:
    samples, ages, inventory = fixture()
    other = deepcopy(samples[0])
    other.update(sample_id="neotoma:sample:3", dataset_id="neotoma:dataset:4")
    samples.append(other)
    ages[other["sample_id"]] = []
    original = inventory["neotoma:dataset:3"]
    original["collection_unit_default_chronology"] = {"present": True, "value": 9}
    inventory["neotoma:dataset:4"] = deepcopy(original)
    inventory["neotoma:dataset:4"]["dataset_id"] = 4
    inventory["neotoma:dataset:4"]["collection_unit_default_chronology"]["value"] = 10
    rows = source_decisions(samples, ages, inventory)["decisions"]
    assert all(
        row["collection_unit_reference_status"] == "conflicting_dataset_unit_references"
        for row in rows
    )
    assert all(row["selected_by_collection_unit_reference"] is None for row in rows)


def test_withheld_unit_reference_never_becomes_an_omitted_or_exposed_source_field() -> (
    None
):
    samples, ages, inventory = fixture()
    source = inventory["neotoma:dataset:3"]
    source["collection_unit_default_chronology"] = None
    source["collection_unit_reference_use_status"] = "withheld"
    source["collection_unit_reference_refusal"] = "historical_reference_differs"
    rows = source_decisions(samples, ages, inventory)["decisions"]
    assert all(
        row["collection_unit_reference_status"] == "reference_use_refused"
        for row in rows
    )
    assert all(
        row["collection_unit_reference_refusal"] == "historical_reference_differs"
        for row in rows
    )
    assert all(row["collection_unit_default_reference"] is None for row in rows)
    assert all(row["selected_by_collection_unit_reference"] is None for row in rows)
    source["collection_unit_default_chronology"] = {"present": True, "value": 9}
    with pytest.raises(ValueError, match="must not expose"):
        source_decisions(samples, ages, inventory)


def test_a_withheld_shared_unit_reference_is_not_inferred_from_another_dataset() -> (
    None
):
    samples, ages, inventory = fixture()
    other = deepcopy(samples[0])
    other.update(sample_id="neotoma:sample:3", dataset_id="neotoma:dataset:4")
    samples.append(other)
    ages[other["sample_id"]] = []
    allowed = inventory["neotoma:dataset:3"]
    allowed["collection_unit_reference_use_status"] = "authorized"
    allowed["collection_unit_default_chronology"] = {"present": True, "value": 9}
    withheld = deepcopy(allowed)
    withheld["dataset_id"] = 4
    withheld["collection_unit_default_chronology"] = None
    withheld["collection_unit_reference_use_status"] = "withheld"
    withheld["collection_unit_reference_refusal"] = "historical_reference_differs"
    inventory["neotoma:dataset:4"] = withheld
    rows = source_decisions(samples, ages, inventory)["decisions"]
    assert all(
        row["collection_unit_reference_status"] == "reference_use_refused"
        for row in rows
    )
    assert all(row["collection_unit_default_reference"] is None for row in rows)
    assert all(row["selected_by_collection_unit_reference"] is None for row in rows)
    assert all(row["collection_unit_reference_refusal"] for row in rows)
