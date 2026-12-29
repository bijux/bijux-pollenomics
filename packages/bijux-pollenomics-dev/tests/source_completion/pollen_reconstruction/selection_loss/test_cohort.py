"""Selection-loss controls retain initial owners and withhold scientific admission."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.selection_loss.cohort import (
    derive,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.selection_loss.products import (
    figure,
    table,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.selection_loss.source import (
    Evidence,
)


def _sample(
    site: int, unit: int, dataset: int, sample: int, country: str, *, candidate: bool
) -> dict[str, Any]:
    return {
        "entity_kind": "sample",
        "site_id": f"neotoma:site:{site}",
        "collection_unit_id": f"neotoma:collection-unit:{unit}",
        "dataset_id": f"neotoma:dataset:{dataset}",
        "sample_id": f"neotoma:sample:{sample}",
        "country_code": country,
        "screen_status": "necessary_candidate" if candidate else "refused",
    }


@pytest.fixture
def evidence() -> Evidence:
    """Set up a repeated-unit source site, a northern pair and an unassigned site."""
    samples = [
        _sample(1, 1, 1, 1, "SE", candidate=True),
        _sample(1, 1, 1, 2, "SE", candidate=True),
        _sample(1, 2, 2, 3, "SE", candidate=False),
        _sample(2, 3, 3, 4, "SE", candidate=True),
        _sample(2, 3, 3, 5, "SE", candidate=True),
        _sample(3, 4, 4, 6, "UNASSIGNED", candidate=True),
    ]
    register = list(samples)
    for kind, field in (
        ("site", "site_id"),
        ("collection_unit", "collection_unit_id"),
        ("dataset", "dataset_id"),
    ):
        register.extend(
            dict(row, entity_kind=kind)
            for row in {row[field]: row for row in samples}.values()
        )
    profiles = [
        {
            "site_id": f"neotoma:site:{site}",
            "sample_count": count,
            "depth_sample_count": count,
            "latitude_band": band,
        }
        for site, count, band in (
            (1, 3, "[55,58) degrees north"),
            (2, 2, "at or north of 67 degrees north"),
            (3, 1, "unresolved"),
        )
    ]
    contexts = [
        {
            "source_record_id": f"neotoma:collection-unit:{unit}",
            "source_site_id": f"neotoma:site:{site}",
            "context_class": environment,
        }
        for unit, site, environment in (
            (1, 1, "lake"),
            (2, 1, "lake"),
            (3, 2, "bog"),
            (4, 3, "unknown"),
        )
    ]
    endpoints = [
        {
            "site_id": f"neotoma:site:{site}",
            "pattern": pattern,
            "profile_pair_count": count,
        }
        for site, pattern, count in (
            (1, "both", 1),
            (2, "neither", 1),
            (3, "unresolved_no_same_profile_endpoint_pair", 0),
        )
    ]
    pairs = [
        {
            "site_id": f"neotoma:site:{site}",
            "dataset_id": f"neotoma:dataset:{dataset}",
            "chronology_id": f"neotoma:chronology:{dataset}:1234",
            "pattern": pattern,
            "younger": {"sample_ids": [f"neotoma:sample:{younger}"]},
            "older": {"sample_ids": [f"neotoma:sample:{older}"]},
        }
        for site, dataset, pattern, younger, older in (
            (1, 1, "both", 1, 2),
            (2, 3, "neither", 4, 5),
        )
    ]
    requests = [
        {
            "request_id": f"depth-{site}",
            "entity_id": f"neotoma:site:{site}",
            "entity_kind": "site",
            "method": "native_depth_observations",
            "execution": "valid",
            "primary_reason": "source_labelled_native_depth_product",
        }
        for site in (1, 2, 3)
    ]
    requests.extend(
        {
            "request_id": f"regional-{site}",
            "entity_id": f"neotoma:site:{site}/collection-unit:{unit}/dataset:{dataset}",
            "entity_kind": "native_dataset_profile",
            "method": "regional_reveals",
            "execution": execution,
            "primary_reason": reason,
        }
        for site, unit, dataset, execution, reason in (
            (1, 1, 1, "technical_failure", "declared_fixture_failure"),
            (2, 3, 3, "not_attempted", "qualified_regional_recipe_not_supplied"),
        )
    )
    return Evidence(register, profiles, pairs, endpoints, contexts, requests, {})


def _row(
    rows: list[dict[str, Any]], country: str, axis: str, stratum: str, stage: str
) -> dict[str, Any]:
    return next(
        row
        for row in rows
        if (row["country_status"], row["stratum_axis"], row["stratum"], row["stage"])
        == (country, axis, stratum, stage)
    )


def test_site_and_sample_denomination_stays_fixed_with_two_native_units(
    evidence: Evidence,
) -> None:
    review = derive(evidence)
    row = _row(review.rows, "SE", "depositional_context", "lake", "preliminary_screen")
    assert (
        row["initial_sites"],
        row["initial_samples"],
        row["retained_sites"],
        row["retained_samples"],
    ) == (1, 3, 1, 2)
    raw = _row(
        review.rows,
        "UNASSIGNED",
        "source_frame",
        "all_registered",
        "historical_endpoint_pair",
    )
    assert (
        raw["initial_sites"],
        raw["initial_samples"],
        raw["retained_sites"],
        raw["unavailable_sites"],
    ) == (1, 1, 0, 1)
    assert raw["retained_samples"] is None


def test_both_positive_mask_does_not_remove_the_northern_denominator(
    evidence: Evidence,
) -> None:
    review = derive(evidence)
    latitude = "at or north of 67 degrees north"
    before = _row(
        review.rows, "SE", "latitude_band", latitude, "historical_endpoint_pair"
    )
    after = _row(
        review.rows, "SE", "latitude_band", latitude, "both_positive_sensitivity"
    )
    assert before["initial_sites"] == after["initial_sites"] == 1
    assert before["retained_samples"] == 2 and after["retained_samples"] == 0
    assert before["retained_sites"] == 1 and after["excluded_sites"] == 1
    assert b"0/1" in figure(review.rows)
    assert b"both_positive_sensitivity" in table(review.rows)


def test_actual_failure_not_attempted_and_missing_recipe_remain_distinct(
    evidence: Evidence,
) -> None:
    review = derive(evidence)
    row = _row(review.rows, "SE", "source_frame", "all_registered", "regional")
    assert (
        row["initial_sites"],
        row["attempted_unsuccessful_sites"],
        row["not_attempted_sites"],
        row["unavailable_sites"],
    ) == (2, 1, 1, 0)
    assert row["request_states"] == {"not_attempted": 1, "technical_failure": 1}
    assert row["retained_samples"] is None
    wrong = deepcopy(evidence)
    wrong.pairs[1]["younger"]["sample_ids"] = ["neotoma:sample:1"]
    with pytest.raises(ValueError, match="crosses its native source owner"):
        derive(wrong)
