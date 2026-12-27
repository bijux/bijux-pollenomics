"""Source identities govern signed-claim accounting, not equal totals."""

from copy import deepcopy
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.swedish_recent_ages.review import (
    review_signed_claims,
)

from .test_claims import claim


def fixture() -> tuple[
    list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]
]:
    owner = {
        "site_id": "site",
        "collection_unit_id": "unit",
        "dataset_id": "dataset",
        "country_code": "SE",
    }
    samples = [{"sample_id": "one", **owner}, {"sample_id": "two", **owner}]
    decisions = [
        {
            **samples[0],
            "screen_status": "refused",
            "lra_admission_status": "refused",
            "reason_codes": ["no_sample_owned_comparable_typed_age"],
            "count_candidate_observations": 1,
        },
        {
            **samples[1],
            "screen_status": "necessary_candidate",
            "lra_admission_status": "refused",
            "reason_codes": [],
            "count_candidate_observations": 1,
        },
    ]
    claims = [
        {
            **claim(-7.4, None, None),
            **owner,
            "subject_type": "sample",
            "subject_id": "one",
            "chronology_claim_id": "c1",
            "chronology_id": "m",
        },
        {
            **claim(19, -2, 30),
            **owner,
            "subject_type": "sample",
            "subject_id": "two",
            "chronology_claim_id": "c2",
            "chronology_id": "m",
        },
    ]
    return samples, decisions, claims


def test_refused_and_candidate_alternatives_remain_separate() -> None:
    samples, decisions, claims = fixture()
    result = review_signed_claims(samples, decisions, claims)
    assert result["sample_routes"] == {
        "refused:negative_source_point": 1,
        "necessary_candidate:nonnegative_point_crossing_zero": 1,
    }
    assert result["lra_admitted_samples"] == 0
    assert all("count_candidate_observations" not in row for row in result["samples"])
    assert result["chronology_selected"] is False
    assert result["point_lead_accounting"] == {
        "baseline_screen_samples": 1,
        "baseline_screen_sites": 1,
        "additional_refused_negative_point_leads": 1,
        "additional_lead_sites": 1,
        "conditional_union_samples": 2,
        "conditional_union_sites": 1,
        "scope": "source-point lead accounting only; no screen pass or scientific admission",
    }
    assert result == review_signed_claims(samples[::-1], decisions[::-1], claims[::-1])


@pytest.mark.parametrize("point_present", [True, False])
def test_bound_only_negative_claim_stays_unresolved_alongside_valid_points(
    point_present: bool,
) -> None:
    samples, decisions, claims = fixture()
    bound = {
        **claim(None, -20, 40),
        **{
            key: samples[0][key]
            for key in ("site_id", "collection_unit_id", "dataset_id", "country_code")
        },
        "subject_type": "sample",
        "subject_id": "one",
        "chronology_claim_id": "c3",
        "chronology_id": "m",
    }
    if not point_present:
        bound["source_payload"].pop("age")
    original = deepcopy(bound)
    claims.append(bound)
    result = review_signed_claims(samples, decisions, claims)
    assert result == review_signed_claims(samples[::-1], decisions[::-1], claims[::-1])
    one = next(row for row in result["samples"] if row["sample_id"] == "one")
    assert one["route"] == "unresolved_source_interval"
    assert {row["claim_id"]: row["classification"] for row in one["claims"]} == {
        "c1": "negative_source_point",
        "c3": "unresolved_source_interval",
    }
    unresolved = next(row for row in one["claims"] if row["claim_id"] == "c3")
    assert (
        unresolved["point_bp"],
        unresolved["younger_bp"],
        unresolved["older_bp"],
    ) == (None, -20, 40)
    assert (
        result["point_lead_accounting"]["additional_refused_negative_point_leads"] == 0
    )
    assert result["chronology_selected"] is False
    assert result["lra_admitted_samples"] == 0
    assert bound == original


def test_roster_and_claim_owner_mutations_are_refused() -> None:
    samples, decisions, claims = fixture()
    changed = deepcopy(decisions)
    changed[0]["sample_id"] = "other"
    with pytest.raises(ValueError, match="rosters differ"):
        review_signed_claims(samples, changed, claims)
    changed_claims = deepcopy(claims)
    changed_claims[0]["dataset_id"] = "other"
    with pytest.raises(ValueError, match="claim owner"):
        review_signed_claims(samples, decisions, changed_claims)
    changed_claims = deepcopy(claims)
    changed_claims.append(deepcopy(changed_claims[0]))
    with pytest.raises(ValueError, match="duplicate"):
        review_signed_claims(samples, decisions, changed_claims)


def test_admitted_status_and_concealed_negative_claim_are_refused() -> None:
    samples, decisions, claims = fixture()
    changed_decisions = deepcopy(decisions)
    changed_decisions[0]["lra_admission_status"] = "accepted"
    with pytest.raises(ValueError, match="status"):
        review_signed_claims(samples, changed_decisions, claims)
    changed_claims = deepcopy(claims)
    changed_claims[0]["refusal_reason"] = None
    with pytest.raises(ValueError, match="posture"):
        review_signed_claims(samples, decisions, changed_claims)
