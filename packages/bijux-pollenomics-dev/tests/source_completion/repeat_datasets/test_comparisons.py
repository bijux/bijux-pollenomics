"""Preserve raw repeats while refusing unsupported independent pools."""

from copy import deepcopy

import pytest

from bijux_pollenomics_dev.source_completion.repeat_datasets.comparisons import (
    check_source_pool,
    compare_pair,
    literal_window_samples,
    matching_vector_leads,
)
from bijux_pollenomics_dev.source_completion.repeat_datasets.records import (
    DatasetRecords,
)


def profile(name: str, unit: str = "unit:a") -> DatasetRecords:
    """Create two supported literal horizons without approving a chronology."""
    dataset = {"dataset_id": name, "site_id": "site:a", "collection_unit_id": unit}
    samples = {f"{name}:{i}": {"source_depth": i} for i in (1, 2)}
    measurements = {
        key: [
            {
                "source_element": "pollen",
                "source_element_type": "pollen",
                "source_value": 5,
            }
        ]
        for key in samples
    }
    ages = {
        key: [
            {
                "chronology_id": "chronology:a",
                "source_age_type": "Calibrated radiocarbon years BP",
                "source_age_value": 100,
            }
        ]
        for key in samples
    }
    return DatasetRecords(dataset, samples, measurements, ages)


def test_parallel_representation_keeps_all_ids_and_cannot_double_a_pool() -> None:
    first, second = profile("first"), profile("second")
    pair = compare_pair(first, second)
    assert pair["retained_sample_ids"] == 4
    assert pair["matching_pollen_vectors_at_shared_depth"] == 2
    assert pair["decision"] == "parallel_measurements_single_representation_per_pool"
    assert pair["physical_core_identity"] == "not_established"
    records = {"first": first, "second": second}
    assert check_source_pool(["first"], records) == 2
    with pytest.raises(ValueError, match="independence decision"):
        check_source_pool(["first", "second"], records)


def test_distinct_units_are_separately_inspectable_even_when_vectors_match() -> None:
    first, second = profile("first"), profile("second", "unit:b")
    pair = compare_pair(first, second)
    assert pair["decision"] == "distinct_units_keep_separate"
    assert pair["matching_pollen_vectors_at_shared_depth"] == 2
    assert pair["depth_axis_comparability"] == "offset_and_common_axis_not_established"
    assert check_source_pool(["second"], {"first": first, "second": second}) == 2


def test_duplicate_depth_does_not_select_one_convenient_sample() -> None:
    first, second = profile("first"), profile("second")
    first.samples["first:2"]["source_depth"] = 1
    pair = compare_pair(first, second)
    assert pair["decision"] == "unresolved_overlap_keep_separate"
    assert pair["horizons"][0]["first_sample_ids"] == ["first:1", "first:2"]
    assert pair["horizons"][0]["literal_pollen_vectors_equal"] is None


def test_conflicting_units_do_not_establish_parallel_horizons() -> None:
    first, second = profile("first"), profile("second")
    first.samples["first:1"]["source_depth_unit"] = "cm"
    second.samples["second:1"]["source_depth_unit"] = "m"
    pair = compare_pair(first, second)
    assert pair["depth_unit_comparison"] == "conflicting_source_depth_units"
    assert pair["decision"] == "unresolved_overlap_keep_separate"


def test_empty_measurements_are_not_matching_count_evidence() -> None:
    first, second = profile("first"), profile("second")
    first.measurements.clear()
    second.measurements.clear()
    pair = compare_pair(first, second)
    assert pair["matching_pollen_vectors_at_shared_depth"] is None
    assert all(row["literal_pollen_vectors_equal"] is None for row in pair["horizons"])
    assert all(
        row["literal_measurement_vectors_equal"] is None for row in pair["horizons"]
    )
    assert matching_vector_leads({"first": first, "second": second}) == []


def test_adjacent_and_cross_dataset_matches_are_review_leads_only() -> None:
    first, second = profile("first"), profile("second")
    leads = matching_vector_leads({"first": first, "second": second})
    assert len(leads) == 1
    assert len(leads[0]["members"]) == 4
    assert leads[0]["status"] == "review_lead_not_proof_of_duplication"
    assert {row["sample_id"] for row in leads[0]["members"]} == {
        "first:1",
        "first:2",
        "second:1",
        "second:2",
    }


def test_perturbed_chronology_changes_window_support_without_more_evidence() -> None:
    first, second = profile("first"), profile("second")
    before = deepcopy(second)
    second.ages["second:1"][0]["source_age_value"] = 400
    pair = compare_pair(first, second)
    assert pair["retained_sample_ids"] == 4
    assert pair["matching_pollen_vectors_at_shared_depth"] == 2
    assert pair["horizons"][0]["literal_age_claims_equal"] is False
    assert literal_window_samples(before, "chronology:a", 0, 350) == [
        "second:1",
        "second:2",
    ]
    assert literal_window_samples(second, "chronology:a", 0, 350) == ["second:2"]


@pytest.mark.parametrize("boundary", [0, 350])
def test_source_window_has_declared_half_open_boundaries(boundary: int) -> None:
    record = profile("first")
    record.ages["first:1"][0]["source_age_value"] = boundary
    selected = literal_window_samples(record, "chronology:a", 0, 350)
    assert ("first:1" in selected) is (boundary == 0)


def test_blocked_count_use_is_unassessed_instead_of_zero_matching_vectors() -> None:
    first, second = profile("first"), profile("second")
    first.dataset["count_use_status"] = "blocked"
    pair = compare_pair(first, second)
    assert pair["matching_pollen_vectors_at_shared_depth"] is None
    assert pair["count_vector_comparison_status"] == "source_use_blocked"
    assert all(row["literal_pollen_vectors_equal"] is None for row in pair["horizons"])


def test_blocked_age_use_does_not_block_an_allowed_count_comparison() -> None:
    first, second = profile("first"), profile("second")
    first.dataset["chronology_use_status"] = "blocked"
    pair = compare_pair(first, second)
    assert pair["matching_pollen_vectors_at_shared_depth"] == 2
    assert pair["age_claim_comparison_status"] == "source_use_blocked"
    assert all(row["literal_age_claims_equal"] is None for row in pair["horizons"])


def test_explicit_source_profile_contradiction_blocks_parallel_axis_claim() -> None:
    first, second = profile("first"), profile("second")
    first.dataset["depth_profile_status"] = "explicit_unit_contradiction"
    pair = compare_pair(first, second)
    assert pair["decision"] == "unresolved_overlap_keep_separate"
    assert pair["matching_pollen_vectors_at_shared_depth"] == 2
    assert pair["depth_profile_status"]["first"] == "explicit_unit_contradiction"


def test_depth_units_alias_cannot_enter_documented_cm_parallel_pool() -> None:
    from bijux_pollenomics_dev.source_completion.repeat_datasets.records import (
        source_depth_units,
    )

    first, second = profile("first"), profile("second")
    second.samples["second:1"]["source_payload"] = {"depth_units": "mm"}
    assert source_depth_units(second.samples["second:1"]) == {"mm"}
    second.dataset["depth_profile_status"] = "explicit_unit_contradiction"
    pair = compare_pair(first, second)
    assert pair["decision"] == "unresolved_overlap_keep_separate"
    assert pair["joint_pool_status"] == "blocked_without_physical_independence_decision"


def test_invalid_depth_unit_blocks_only_its_pair() -> None:
    from bijux_pollenomics_dev.source_completion.repeat_datasets.records import (
        depth_profile_status,
    )

    first, second = profile("first"), profile("second")
    second.samples["second:1"]["source_payload"] = {"depth_units": " "}
    second.dataset["depth_profile_status"] = depth_profile_status(
        second.samples.values()
    )
    pair = compare_pair(first, second)
    assert second.dataset["depth_profile_status"] == "invalid_source_depth_unit"
    assert pair["depth_unit_comparison"] == "invalid_source_depth_unit"
    assert pair["decision"] == "unresolved_overlap_keep_separate"
    assert (
        depth_profile_status(profile("independent").samples.values())
        == "documented_neotoma_cm"
    )


def test_missing_age_and_one_sided_measurements_remain_unresolved() -> None:
    first, second = profile("first"), profile("second")
    first.measurements.pop("first:1")
    first.ages.pop("first:1")
    second.ages.pop("second:1")
    second.ages.pop("second:2")
    pair = compare_pair(first, second)
    first_depth = pair["horizons"][0]
    assert first_depth["literal_pollen_vectors_equal"] is None
    assert first_depth["literal_measurement_vectors_equal"] is None
    assert first_depth["literal_age_claims_equal"] is None
    assert pair["horizons"][1]["literal_pollen_vectors_equal"] is True
    assert pair["horizons"][1]["literal_age_claims_equal"] is None
    assert pair["decision"] == "unresolved_overlap_keep_separate"
