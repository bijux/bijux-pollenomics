"""Unassigned periods and alternative models cannot create measured zeros."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.neotoma.cereal_observability.inventory import (
    build_inventory,
)
from bijux_pollenomics_dev.source_completion.neotoma.cereal_observability.recovery import (
    assess_recovery,
)
from bijux_pollenomics_dev.source_completion.neotoma.cereal_observability.summaries import (
    reader_trace,
    summarize,
)

from .test_inventory import fixture


def test_unassessed_window_totals_are_null_and_unassigned_conserves() -> None:
    counts, vocabulary = fixture()
    inventory = build_inventory(counts, vocabulary)
    summary = summarize(inventory, {})
    assert len(summary["window_totals"]) == 26
    windows = [r for r in summary["window_totals"] if r["window"] is not None]
    assert all(r["native"] is None and r["sample_count"] is None for r in windows)
    unassigned = next(r for r in summary["window_totals"] if r["window"] is None)
    assert unassigned["query_slots"] == 8
    assert unassigned["native"]["recorded_positive"] == 1
    assert unassigned["native"]["recorded_zero"] == 0
    positive = next(
        r for r in inventory["rows"] if r["native_status"] == "recorded_positive"
    )
    absent = next(
        r
        for r in inventory["rows"]
        if r["sample_id"] == "neotoma:sample:2" and r["native_taxon_id"] == 3926
    )
    assert reader_trace(inventory["rows"], positive["row_id"])["native_value"] == "2"
    trace = reader_trace(inventory["rows"], absent["row_id"])
    assert trace["native_value"] is None
    assert trace["observed_panel_sums_json"] == '{"NISP": "100"}'
    assert trace["terrestrial_denominator_status"] == "not_admitted"
    assert trace["detection_probability"] is None


def test_each_alternative_model_has_its_own_complete_partition() -> None:
    counts, vocabulary = fixture()
    inventory = build_inventory(counts, vocabulary)
    age = {
        key: counts["samples"][0][key]
        for key in ("site_id", "dataset_id", "collection_unit_id", "sample_id")
    }
    review = {
        "source_age_rows": [
            {**age, "chronology_id": "model:a", "window": 0},
            {**age, "chronology_id": "model:b", "window": 1},
        ]
    }
    summary = summarize(inventory, review)
    for model in ("model:a", "model:b"):
        partition = [r for r in summary["window_totals"] if r["chronology_id"] == model]
        assert sum(r["query_slots"] for r in partition) == 8
        assert next(r for r in partition if r["window"] is None)["sample_count"] == 1
    assert summary["site_totals"][0]["query_slots"] == 8
    review["source_age_rows"].append({**age, "chronology_id": "model:a", "window": 1})
    with pytest.raises(ValueError, match="conflicting"):
        summarize(inventory, review)


@pytest.mark.parametrize("change", ["slot", "owner", "sample", "window"])
def test_bad_population_or_age_owner_refuses(change: str) -> None:
    counts, vocabulary = fixture()
    inventory = build_inventory(counts, vocabulary)
    age = {
        key: counts["samples"][0][key]
        for key in ("site_id", "dataset_id", "collection_unit_id", "sample_id")
    }
    age.update(chronology_id="model:a", window=0)
    if change == "slot":
        inventory["rows"].pop()
    elif change == "owner":
        age["site_id"] = "neotoma:site:2"
    elif change == "sample":
        inventory["samples"].append(deepcopy(inventory["samples"][0]))
    else:
        age["window"] = True
    with pytest.raises(ValueError):
        summarize(inventory, {"source_age_rows": [age]})


def test_conditional_zero_gain_is_distinct_from_resolved_sample_states() -> None:
    rows = []
    for i in range(4):
        rows.append(
            {
                "sample_id": f"neotoma:sample:{i}",
                "dataset_id": "neotoma:dataset:19913",
                "native_taxon_id": 3926,
                "native_status": "recorded_positive" if i % 2 == 0 else "unreported",
                "reporting_status": "recorded_positive"
                if i % 2 == 0
                else "recorded_zero",
            }
        )
    windows: dict[str, Any] = {
        "profile_windows": [
            {
                "chronology_id": "model:a",
                "window": i,
                "lower_inclusive_bp": lo,
                "upper_exclusive_bp": hi,
                "sample_ids": [
                    f"neotoma:sample:{2 * i}",
                    f"neotoma:sample:{2 * i + 1}",
                ],
            }
            for i, lo, hi in [(0, 0, 100), (1, 100, 350)]
        ]
    }
    original = {"rows": [{"sample_id": row["sample_id"]} for row in rows]}
    result = assess_recovery({"rows": rows}, windows, original)
    candidate = result["qualified_candidate"]
    assert candidate["models"][0]["binary_paired_reporting_detection_gain_best"] == 0
    assert candidate["models"][0]["binary_paired_reporting_detection_gain_worst"] == 0
    assert (
        sum(
            r["resolved_recorded_zero_sample_states"]
            for r in candidate["models"][0]["endpoints"]
        )
        == 2
    )
    assert candidate["cost"] is None
    assert result["other_source_protocol_candidates"]["cost"] is None
    assert result["other_source_protocol_candidates"]["status"].startswith(
        "incomparable"
    )
    windows["profile_windows"][1]["sample_ids"] = []
    result = assess_recovery({"rows": rows}, windows, original)
    assert (
        result["qualified_candidate"]["models"][0][
            "binary_paired_reporting_detection_gain_best"
        ]
        is None
    )


def test_actual_endpoint_projection_keeps_unknown_model_and_one_sided_alternative() -> (
    None
):
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.observed_profiles.endpoints import (
        review_endpoints,
    )

    counts, vocabulary = fixture()
    for row in [
        *counts["samples"],
        *counts["observations"],
        *counts["denominator_constraints"],
    ]:
        row["dataset_id"] = "neotoma:dataset:19913"
    claims = {}
    for sample, model in zip(counts["samples"], (None, 10), strict=True):
        claims[sample["sample_id"]] = [
            {
                **{
                    key: sample[key]
                    for key in (
                        "dataset_id",
                        "site_id",
                        "collection_unit_id",
                        "country_code",
                    )
                },
                "subject_id": sample["sample_id"],
                "chronology_claim_id": "claim:" + sample["sample_id"],
                "chronology_id": "neotoma:chronology:1:10" if model else None,
                "source_payload": {
                    "chronologyid": model,
                    "age": 50,
                    "agetype": "Calendar years BP",
                    "ageolder": None,
                    "ageyounger": None,
                },
            }
        ]
    review = review_endpoints(counts, [], claims, {})
    unknown = next(
        row
        for row in review["source_age_rows"]
        if row["status"] == "unresolved_native_chronology_identity"
    )
    assert unknown["source_age"]["chronologyid"] is None
    inventory = build_inventory(counts, vocabulary, window_review=review)
    summary = summarize(inventory, review)
    assert (
        next(row for row in summary["window_totals"] if row["window"] is None)[
            "sample_count"
        ]
        == 1
    )
    unresolved_slot = next(
        row for row in inventory["rows"] if row["sample_id"] == unknown["sample_id"]
    )
    assert (
        "unresolved_native_chronology_identity"
        in unresolved_slot["window_memberships_json"]
    )
    original = {
        "rows": [{"sample_id": sample["sample_id"]} for sample in counts["samples"]]
    }
    candidate = assess_recovery(inventory, review, original)["qualified_candidate"][
        "models"
    ][0]
    assert candidate["chronology_id"] == "neotoma:chronology:1:10"
    assert (
        candidate["endpoints"][1]["recovered_decision"]
        == "unavailable_no_dated_samples"
    )
    assert candidate["binary_paired_reporting_detection_gain_best"] is None


def test_unresolved_baseline_has_bounds_not_a_singleton_gain() -> None:
    rows = [
        {
            "sample_id": f"sample:{i}",
            "dataset_id": "neotoma:dataset:19913",
            "native_taxon_id": 3926,
            "native_status": "unreported",
            "reporting_status": "recorded_positive",
        }
        for i in (0, 1)
    ]
    windows = {
        "profile_windows": [
            {
                "chronology_id": "model",
                "window": i,
                "lower_inclusive_bp": lo,
                "upper_exclusive_bp": hi,
                "sample_ids": [f"sample:{i}"],
            }
            for i, lo, hi in [(0, 0, 100), (1, 100, 350)]
        ]
    }
    result = assess_recovery(
        {"rows": rows},
        windows,
        {"rows": [{"sample_id": row["sample_id"]} for row in rows]},
    )
    model = result["qualified_candidate"]["models"][0]
    assert model["binary_paired_reporting_detection_gain_worst"] == 0
    assert model["binary_paired_reporting_detection_gain_best"] == 1
    assert model["ranking_status"] == "qualified_conditional_unknown_baseline_bound"
