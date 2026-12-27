"""Observed source labels and chronology rights remain separate."""

from copy import deepcopy
from types import SimpleNamespace
from typing import Any, cast

import pytest

from bijux_pollenomics_dev.source_completion.swedish_whole_site_recovery.records import (
    build_records,
)
from bijux_pollenomics_dev.source_completion.swedish_whole_site_recovery.roster import (
    whole_site_roster,
)
from bijux_pollenomics_dev.source_completion.swedish_whole_site_recovery.source import (
    SourceReview,
)


def _fixture() -> tuple[SourceReview, list[dict[str, Any]]]:
    def sample(
        n: int, site: int, unit: int, dataset: int, screen: str, use: str
    ) -> dict[str, Any]:
        return {
            "sample_id": f"neotoma:sample:{n}",
            "site_id": f"neotoma:site:{site}",
            "collection_unit_id": f"neotoma:collection-unit:{unit}",
            "dataset_id": f"neotoma:dataset:{dataset}",
            "country_code": "SE",
            "retained_screen_status": screen,
            "source_use_status": use,
        }

    rows = [
        sample(1, 1, 1, 1, "refused", "permitted"),
        sample(2, 1, 2, 2, "refused", "blocked"),
        sample(3, 2, 3, 3, "refused", "permitted"),
        sample(4, 2, 3, 3, "necessary_candidate", "permitted"),
    ]
    roster = whole_site_roster(rows)
    obs = [
        {
            **{
                k: rows[0][k]
                for k in ("sample_id", "site_id", "collection_unit_id", "dataset_id")
            },
            "observation_id": "native:observation:1",
            "source_use_status": "permitted",
            "source_reported_name": "Secale-type",
            "source_element": "pollen",
            "source_element_type": "pollen",
            "source_unit": "NISP",
            "exact_numeric_value": "0",
            "native_pollen_status": "literal_source_pollen",
        },
        {
            **{
                k: rows[1][k]
                for k in ("sample_id", "site_id", "collection_unit_id", "dataset_id")
            },
            "observation_id": "native:observation:2",
            "source_use_status": "blocked",
            "source_reported_name": None,
            "source_element": None,
            "exact_numeric_value": None,
        },
    ]
    counts = {
        "samples": rows,
        "observations": obs,
        "source_use": {
            "purpose": "swedish-observed-site-profiles",
            "permitted": {"neotoma:dataset:1": {}},
            "metadata_authorities": {"neotoma:dataset:1": []},
        },
        "profile_source_metadata": {
            "neotoma:dataset:1": {"site_name": {"value": "Example"}}
        },
    }
    ages = {
        "neotoma:dataset:1": {"status": "refused", "reason": "policy_denied"},
        "neotoma:dataset:2": {
            "status": "permitted",
            "reason": None,
            "samples": {"neotoma:sample:2": {"claims": []}},
            "sample_support": {"2": {"depth": {"present": True, "value": 2}}},
            "chronologies": {"present": True, "value": []},
        },
    }
    fake = cast(
        SourceReview,
        SimpleNamespace(
            counts=counts,
            roster=roster,
            chronologies=ages,
            assert_unchanged=lambda: None,
        ),
    )
    searches = [
        {
            "site_id": rows[n]["site_id"],
            "collection_unit_id": rows[n]["collection_unit_id"],
            "dataset_id": rows[n]["dataset_id"],
            "external_core_binding": "not_established",
            "scientific_chronology_selection": "not_supplied",
            "search_review": "Finite search; core evidence unresolved.",
            "candidate_url": None,
        }
        for n in (0, 1)
    ]
    return fake, searches


def test_count_and_age_refusals_remain_independent_and_partitioned() -> None:
    review, searches = _fixture()
    result = build_records(review, searches)
    by_sample = {row["sample_id"]: row for row in result["samples"]}
    first = by_sample["neotoma:sample:1"]
    second = by_sample["neotoma:sample:2"]
    assert (
        first["source_label_match_count"] == 1
        and first["source_label_matches"][0]["source_value"] == "0"
    )
    assert (
        first["chronology_use_status"] == "refused"
        and first["source_age_claims"] is None
    )
    assert (
        second["source_label_match_count"] is None
        and second["source_label_matches"] is None
    )
    assert (
        second["chronology_use_status"] == "permitted"
        and second["chronology_source_support"]["depth"]["value"] == 2
    )
    assert (
        first["reporting_completeness"]
        == second["reporting_completeness"]
        == "not_established"
    )
    site = result["sites"][0]
    assert site["source_label_match_count"] is None
    assert (
        site["permitted_source_label_match_count"] == 1
        and site["source_search_withheld"] is True
    )
    assert site["source_chronology_models"]["neotoma:dataset:1"] == {
        "status": "refused",
        "reason": "policy_denied",
    }
    assert site["source_chronology_models"]["neotoma:dataset:2"][
        "source_chronologies"
    ] == {"present": True, "value": []}
    assert result["screen_partition"] == {
        "candidates": ["neotoma:sample:4"],
        "whole_site_exclusions": ["neotoma:sample:1", "neotoma:sample:2"],
        "partial_site_exclusions": ["neotoma:sample:3"],
    }


def test_missing_label_is_not_measured_zero() -> None:
    review, searches = _fixture()
    review.counts["observations"][0]["source_reported_name"] = "Poaceae"
    row = build_records(review, searches)["samples"][0]
    assert (
        row["source_label_match_count"] == 0
        and row["reporting_completeness"] == "not_established"
    )


def test_foreign_search_or_refused_source_values_refuse() -> None:
    review, searches = _fixture()
    wrong = deepcopy(searches)
    wrong[0]["collection_unit_id"] = "neotoma:collection-unit:2"
    with pytest.raises(ValueError, match="unsupported owner"):
        build_records(review, wrong)
    review.counts["observations"][1]["source_reported_name"] = "Secale"
    with pytest.raises(ValueError, match="Refused observation"):
        build_records(review, searches)
