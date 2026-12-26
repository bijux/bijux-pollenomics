"""Selected native age fields must bind every projected occurrence."""

from copy import deepcopy
from decimal import Decimal
from typing import Any

import pytest

from bijux_pollenomics.collection.sources.neotoma.relational.identifiers import digest
from bijux_pollenomics_dev.source_completion.swedish_recent_ages.authorized_claims import (
    reconcile_authorized_claims,
    same_native_value,
)


def inputs() -> tuple[dict[str, Any], list[dict[str, Any]]]:
    age = {"age": Decimal("0.1"), "chronologyid": 1, "ageyounger": None}
    selected = {
        "site_id": 1,
        "collection_unit_id": 2,
        "dataset_id": 3,
        "sample_ages": {
            "4": {"present": True, "value": [age, deepcopy(age)]},
            "5": {"present": False, "value": None},
        },
    }
    claim = {
        "subject_type": "sample",
        "subject_id": "neotoma:sample:4",
        "site_id": "neotoma:site:1",
        "collection_unit_id": "neotoma:collection-unit:2",
        "dataset_id": "neotoma:dataset:3",
        "chronology_claim_id": "",
        "source_payload": {"age": 0.1, "chronologyid": 1, "ageyounger": None},
    }
    key = digest(
        {
            "sample_id": claim["subject_id"],
            "dataset_id": claim["dataset_id"],
            "source_payload": claim["source_payload"],
        }
    )[:24]
    claim["chronology_claim_id"] = f"neotoma:age-claim:{key}:1"
    claim["source_relation_path"] = (
        f"{claim['dataset_id']}/{claim['subject_id']}/ages/{key}:1"
    )
    other = deepcopy(claim)
    other["chronology_claim_id"] = f"neotoma:age-claim:{key}:2"
    other["source_relation_path"] = (
        f"{claim['dataset_id']}/{claim['subject_id']}/ages/{key}:2"
    )
    return selected, [claim, other]


def test_occurrence_multiplicity_and_missing_field_remain_distinct() -> None:
    selected, claims = inputs()
    result = reconcile_authorized_claims(selected, claims)
    assert len(result["neotoma:sample:4"]["claims"]) == 2
    assert result["neotoma:sample:5"] == {
        "ages_present": False,
        "ages_null": False,
        "claims": [],
    }
    with pytest.raises(ValueError, match="occurrence counts"):
        reconcile_authorized_claims(selected, claims[:1])


def test_values_reject_boolean_aliasing_and_lost_decimal_digits() -> None:
    assert not same_native_value(True, 1)
    assert same_native_value(Decimal("0.1"), 0.1)
    assert not same_native_value(Decimal("0.10000000000000001"), 0.1)
    assert not same_native_value({"age": None}, {})
    selected, claims = inputs()
    changed = deepcopy(claims)
    changed[0]["source_payload"]["chronologyid"] = True
    with pytest.raises(ValueError, match="occurrence identity"):
        reconcile_authorized_claims(selected, changed)
    changed = deepcopy(claims)
    changed[0]["dataset_id"] = "neotoma:dataset:99"
    with pytest.raises(ValueError, match="owner"):
        reconcile_authorized_claims(selected, changed)


def test_native_owners_and_occurrences_cannot_be_reassigned() -> None:
    selected, claims = inputs()
    for invalid in (True, 1.0, 0):
        changed = deepcopy(selected)
        changed["site_id"] = invalid
        with pytest.raises(ValueError, match="owners"):
            reconcile_authorized_claims(changed, claims)
    changed_claims = deepcopy(claims)
    changed_claims[0]["subject_id"] = "neotoma:sample:5"
    with pytest.raises(ValueError, match="occurrence identity"):
        reconcile_authorized_claims(selected, changed_claims)
    changed_claims = deepcopy(claims)
    changed_claims[1]["chronology_claim_id"] = changed_claims[0]["chronology_claim_id"]
    with pytest.raises(ValueError, match="identity or owner"):
        reconcile_authorized_claims(selected, changed_claims)
    changed_claims = deepcopy(claims)
    changed_claims[1]["chronology_claim_id"] = (
        changed_claims[1]["chronology_claim_id"].rsplit(":", 1)[0] + ":999"
    )
    changed_claims[1]["source_relation_path"] = (
        changed_claims[1]["source_relation_path"].rsplit(":", 1)[0] + ":999"
    )
    with pytest.raises(ValueError, match="ordinals"):
        reconcile_authorized_claims(selected, changed_claims)


def test_absent_and_empty_age_fields_are_not_interchangeable() -> None:
    selected, claims = inputs()
    selected["sample_ages"]["5"] = {"present": True, "value": []}
    assert reconcile_authorized_claims(selected, claims)["neotoma:sample:5"] == {
        "ages_present": True,
        "ages_null": False,
        "claims": [],
    }
    selected["sample_ages"]["5"] = {"present": True, "value": None}
    assert reconcile_authorized_claims(selected, claims)["neotoma:sample:5"] == {
        "ages_present": True,
        "ages_null": True,
        "claims": [],
    }
    selected["sample_ages"]["5"] = {"present": False, "value": []}
    with pytest.raises(ValueError, match="presence"):
        reconcile_authorized_claims(selected, claims)
