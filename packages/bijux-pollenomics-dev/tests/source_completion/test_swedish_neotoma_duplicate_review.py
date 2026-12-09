"""Parallel source samples keep their owners when count vectors agree."""

from __future__ import annotations

import pytest

from bijux_pollenomics_dev.source_completion import swedish_neotoma_duplicate_review


def test_matching_depths_keep_distinct_dataset_sample_owners() -> None:
    first = {"a": {"sample_id": "a", "dataset_id": "first", "source_depth": 1}}
    second = {"b": {"sample_id": "b", "dataset_id": "second", "source_depth": 1}}
    pairs = swedish_neotoma_duplicate_review._paired_sample_owners(first, second)
    assert pairs == [
        {"depth": 1, "sample_ids_by_dataset": {"first": "a", "second": "b"}}
    ]


def test_duplicate_depth_or_shared_sample_id_refuses_pairing() -> None:
    first = {"a": {"sample_id": "a", "dataset_id": "first", "source_depth": 1}}
    duplicate_depth = {
        "b": {"sample_id": "b", "dataset_id": "second", "source_depth": 1},
        "c": {"sample_id": "c", "dataset_id": "second", "source_depth": 1},
    }
    with pytest.raises(ValueError, match="sample owners"):
        swedish_neotoma_duplicate_review._paired_sample_owners(first, duplicate_depth)
    shared_id = {"a": {"sample_id": "a", "dataset_id": "second", "source_depth": 1}}
    with pytest.raises(ValueError, match="sample owners"):
        swedish_neotoma_duplicate_review._paired_sample_owners(first, shared_id)


def test_name_aggregation_does_not_establish_variable_equivalence() -> None:
    from collections import Counter, defaultdict

    sample_depths: dict[str, tuple[str, float]] = {
        "a": ("first", 1),
        "b": ("second", 1),
    }
    base = {
        "source_reported_name": "Oak",
        "source_element": "pollen",
        "source_element_type": "pollen",
        "source_unit": "NISP",
        "unit_family": "count",
        "detection_status": "reported_value",
    }
    rows = [
        {
            **base,
            "dataset_id": "first",
            "sample_id": "a",
            "variable_id": "x",
            "source_value": 5,
        },
        {
            **base,
            "dataset_id": "first",
            "sample_id": "a",
            "variable_id": "y",
            "source_value": 10,
        },
        {
            **base,
            "dataset_id": "second",
            "sample_id": "b",
            "variable_id": "z",
            "source_value": 15,
        },
    ]
    counts: dict[tuple[str, float], Counter[str]] = defaultdict(Counter)
    swedish_neotoma_duplicate_review._accumulate_name_counts(
        counts, sample_depths, rows
    )
    assert counts["first", 1] == counts["second", 1] == {"Oak": 15}
    assert (
        "complete source-variable equivalence"
        in swedish_neotoma_duplicate_review.COMPARISON_SCOPE
    )


def test_observation_cannot_claim_another_dataset_sample() -> None:
    from collections import Counter, defaultdict

    rows = [{"sample_id": "a", "dataset_id": "second"}]
    with pytest.raises(ValueError, match="sample owner"):
        swedish_neotoma_duplicate_review._accumulate_name_counts(
            defaultdict(Counter), {"a": ("first", 1)}, rows
        )


def test_reported_zero_is_distinct_from_omitted_name() -> None:
    from collections import Counter, defaultdict

    counts: dict[tuple[str, float], Counter[str]] = defaultdict(Counter)
    swedish_neotoma_duplicate_review._accumulate_name_counts(
        counts,
        {"a": ("first", 1)},
        [
            {
                "dataset_id": "first",
                "sample_id": "a",
                "source_reported_name": "Oak",
                "source_element": "pollen",
                "source_element_type": "pollen",
                "source_unit": "NISP",
                "unit_family": "count",
                "detection_status": "reported_value",
                "source_value": 0,
            }
        ],
    )
    assert dict(counts["first", 1]) == {"Oak": 0}
    assert not swedish_neotoma_duplicate_review._same_name_counts(
        counts["first", 1], Counter()
    )
    assert swedish_neotoma_duplicate_review._same_name_counts(
        Counter({"Oak": 0}), Counter({"Oak": 0})
    )
