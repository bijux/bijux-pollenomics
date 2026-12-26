"""Screen and native owners remain distinct from chronology recovery."""

from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.swedish_age_recovery.review import (
    review_chronology_gaps,
)


def sample(key: str, site: str, depth: int) -> dict[str, Any]:
    return {
        "sample_id": key,
        "site_id": site,
        "collection_unit_id": "unit",
        "dataset_id": "dataset",
        "country_code": "SE",
        "source_depth": depth,
        "source_payload": {"depth": depth},
    }


def decision(
    key: str, site: str, status: str, claims: tuple[str, ...] = ()
) -> dict[str, Any]:
    return {
        "sample_id": key,
        "site_id": site,
        "collection_unit_id": "unit",
        "dataset_id": "dataset",
        "country_code": "SE",
        "screen_status": status,
        "reason_codes": []
        if status == "necessary_candidate"
        else ["no_sample_owned_comparable_typed_age"],
        "owned_comparable_age_claim_ids": list(claims),
        "count_candidate_observations": 1,
    }


def age(
    key: str,
    sample_id: str,
    site: str,
    status: str,
    reason: str | None = None,
    value: int | None = None,
    younger: int | None = None,
) -> dict[str, Any]:
    return {
        "chronology_claim_id": key,
        "subject_id": sample_id,
        "subject_type": "sample",
        "site_id": site,
        "collection_unit_id": "unit",
        "dataset_id": "dataset",
        "country_code": "SE",
        "comparability_status": status,
        "refusal_reason": reason,
        "source_age_type": None,
        "source_age_value": value,
        "source_age_younger": younger,
        "source_age_older": None,
    }


def fixture() -> tuple[
    list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]
]:
    samples = [
        sample("a", "lost", 0),
        sample("b", "mixed", 4),
        sample("c", "mixed", 5),
        sample("d", "retained", 6),
    ]
    decisions = [
        decision("a", "lost", "refused"),
        decision("b", "mixed", "refused"),
        decision("c", "mixed", "necessary_candidate", ("valid",)),
        decision("d", "retained", "necessary_candidate", ("valid2",)),
    ]
    claims = [
        age("none", "a", "lost", "unresolved"),
        age("negative", "b", "mixed", "refused", "negative_bp", -1),
        age("valid", "c", "mixed", "comparable"),
        age("alternative", "c", "mixed", "refused", "negative_bp", 2, -1),
        age("valid2", "d", "retained", "comparable"),
    ]
    return samples, decisions, claims


def test_site_partition_and_claim_alternative_do_not_invent_recovery() -> None:
    samples, decisions, claims = fixture()
    review = review_chronology_gaps(samples, decisions, claims)
    assert review.summary["samples_before_screen"] == 4
    assert review.summary["site_loss_counts"] == {
        "complete": 1,
        "partial": 1,
        "none": 1,
    }
    assert review.summary["candidate_samples_with_negative_alternatives"] == 1
    assert review.summary["candidate_negative_claim_rows"] == 1
    assert review.summary["age_route_counts"] == {
        "negative_refused_point": 1,
        "no_typed_or_numeric_age": 1,
    }
    assert review.samples[0]["source_depth"] == 0
    assert review.samples[0]["depth_unit"] == "not_asserted"
    assert review == review_chronology_gaps(
        list(reversed(samples)), list(reversed(decisions)), list(reversed(claims))
    )


@pytest.mark.parametrize(
    "alteration",
    [
        "missing_screen",
        "foreign_owner",
        "depth_changed",
        "comparable_removed",
        "duplicate_claim",
        "invented_state",
    ],
)
def test_source_or_screen_mismatch_is_refused(alteration: str) -> None:
    samples, decisions, claims = fixture()
    if alteration == "missing_screen":
        decisions.pop()
    if alteration == "foreign_owner":
        claims[0]["dataset_id"] = "foreign"
    if alteration == "depth_changed":
        samples[0]["source_depth"] = 1
    if alteration == "comparable_removed":
        decisions[2]["owned_comparable_age_claim_ids"] = []
    if alteration == "duplicate_claim":
        claims.append(dict(claims[0]))
    if alteration == "invented_state":
        decisions[0]["screen_status"] = "candidate"
    with pytest.raises(ValueError):
        review_chronology_gaps(samples, decisions, claims)


def test_count_only_refusal_is_retained_without_losing_its_comparable_age() -> None:
    samples, decisions, claims = fixture()
    decisions[2]["screen_status"] = "refused"
    decisions[2]["reason_codes"] = ["no_numeric_count_candidate"]
    decisions[2]["count_candidate_observations"] = 0
    review = review_chronology_gaps(samples, decisions, claims)
    row = next(row for row in review.samples if row["sample_id"] == "c")
    assert row["age_route"] == "not_an_age_refusal"
    assert row["count_candidate_observations"] == 0
    assert "valid" in row["age_claim_ids"]
    assert row["age_refusal_reasons"] == ["negative_bp"]


def test_multiple_comparable_claims_remain_attributed_to_source_site() -> None:
    samples, decisions, claims = fixture()
    decisions[2]["owned_comparable_age_claim_ids"].append("second")
    claims.append(age("second", "c", "mixed", "comparable"))
    review = review_chronology_gaps(samples, decisions, claims)
    assert review.summary["sites_with_multiple_comparable_claims"] == 1
    assert review.summary["comparable_claim_counts"]["2"] == 1
    site = next(row for row in review.sites if row["site_id"] == "mixed")
    assert site["multiple_comparable_claim_samples"] == 1


def test_age_only_counts_remain_distinct_from_combined_screen() -> None:
    samples, decisions, claims = fixture()
    decisions[2]["screen_status"] = "refused"
    decisions[2]["reason_codes"] = ["no_numeric_count_candidate"]
    decisions[2]["count_candidate_observations"] = 0
    review = review_chronology_gaps(samples, decisions, claims)
    assert review.summary["samples_before_screen"] == 4
    assert review.summary["samples_with_comparable_source_age"] == 2
    assert review.summary["samples_without_comparable_source_age"] == 2
    assert review.summary["sites_with_comparable_source_age"] == 2
    assert review.summary["sites_without_comparable_source_age"] == 1
    assert review.summary["samples_screen_candidates"] == 1
    assert review.summary["site_loss_counts"]["complete"] == 2
    assert (
        next(row for row in review.sites if row["site_id"] == "mixed")[
            "comparable_age_samples"
        ]
        == 1
    )
