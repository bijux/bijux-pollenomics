"""Age-claim counts cannot hide swaps or missing sample ownership."""

from copy import deepcopy
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.swedish_register.chronology_ownership import (
    verify_age_claims,
)
from bijux_pollenomics_dev.source_completion.swedish_register.model import (
    reconcile_register,
)


def evidence() -> Any:
    site = {"site_id": "s", "source_site_id": 1, "country_code": "SE"}
    unit = {"site_id": "s", "collection_unit_id": "u", "country_code": "SE"}
    dataset = dict(unit, dataset_id="d")
    samples = [dict(dataset, sample_id=f"p{i}") for i in (1, 2)]
    screen = [
        dict(
            row,
            screen_status="candidate",
            lra_admission_status="refused",
            reason_codes=[],
            owned_comparable_age_claim_ids=[f"c{i}"],
        )
        for i, row in enumerate(samples, 1)
    ]
    claims = [
        dict(
            dataset,
            chronology_claim_id=f"c{i}",
            subject_type="sample",
            subject_id=f"p{i}",
            comparability_status="comparable",
        )
        for i in (1, 2)
    ]
    return reconcile_register([site], [unit], [dataset], samples, screen, {1}), claims


def test_comparable_claims_match_each_sample_without_selecting_model() -> None:
    register, claims = evidence()
    verify_age_claims(register, claims)
    assert register.samples[0]["owned_comparable_age_claim_ids"] == ["c1"]


@pytest.mark.parametrize(
    "mutation",
    ["swap", "duplicate", "foreign_owner", "unknown_sample", "noncomparable"],
)
def test_equal_count_claim_substitution_and_invalid_owners_are_refused(
    mutation: str,
) -> None:
    register, original = evidence()
    claims = deepcopy(original)
    if mutation == "swap":
        claims[0]["subject_id"], claims[1]["subject_id"] = (
            claims[1]["subject_id"],
            claims[0]["subject_id"],
        )
    elif mutation == "duplicate":
        claims[1]["chronology_claim_id"] = claims[0]["chronology_claim_id"]
    elif mutation == "foreign_owner":
        claims[0]["dataset_id"] = "other"
    elif mutation == "unknown_sample":
        claims[0]["subject_id"] = "missing"
    else:
        claims[0]["comparability_status"] = "unresolved"
    with pytest.raises(ValueError):
        verify_age_claims(register, claims)
