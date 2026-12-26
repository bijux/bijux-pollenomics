"""Shared source decisions are counted once and do not imply full recovery."""

from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.swedish_age_recovery.blockers import (
    EvidenceDependency,
    describe_dependencies,
)


def test_shared_regional_dependency_and_other_missing_input_are_not_double_counted() -> (
    None
):
    shared = EvidenceDependency(
        "regional", "source_availability", "unresolved", "source review"
    )
    counts = EvidenceDependency("count", "count_support", "unresolved", "count review")
    samples = [
        {
            "sample_id": f"s{i}",
            "site_id": f"site{i}",
            "required_dependencies": ["regional"] + (["count"] if i == 0 else []),
        }
        for i in range(5)
    ]
    rows = {
        row["dependency_id"]: row
        for row in describe_dependencies(samples, [counts, shared])
    }
    assert len(rows) == 2
    assert rows["regional"]["affected_source_sites"] == 5
    assert rows["regional"]["affected_samples"] == 5
    assert rows["regional"]["samples_with_other_unresolved_requirements"] == 1
    assert rows["regional"]["recovered_samples"] is None
    assert rows["regional"]["independent_basins"] is None
    assert rows["regional"]["ranking_status"] == "not_ranked_without_qualified_inputs"
    assert rows == {
        row["dependency_id"]: row
        for row in describe_dependencies(list(reversed(samples)), [shared, counts])
    }


@pytest.mark.parametrize(
    "kind",
    [
        "duplicate_sample",
        "unknown_dependency",
        "duplicate_requirement",
        "orphan_dependency",
    ],
)
def test_incomplete_dependency_roster_is_refused(kind: str) -> None:
    item = EvidenceDependency("age", "chronology", "unresolved", "chronology review")
    samples: list[dict[str, Any]] = [
        {"sample_id": "s", "site_id": "site", "required_dependencies": ["age"]}
    ]
    dependencies = [item]
    if kind == "duplicate_sample":
        samples.append(dict(samples[0]))
    if kind == "unknown_dependency":
        samples[0]["required_dependencies"] = ["other"]
    if kind == "duplicate_requirement":
        samples[0]["required_dependencies"] = ["age", "age"]
    if kind == "orphan_dependency":
        dependencies.append(
            EvidenceDependency("unused", "source", "unresolved", "source review")
        )
    with pytest.raises(ValueError):
        describe_dependencies(samples, dependencies)


def test_recorded_screen_and_unassessed_requirements_remain_separate() -> None:
    from bijux_pollenomics_dev.source_completion.swedish_age_recovery.blockers import (
        recorded_dependencies,
    )

    rows = [
        {
            "sample_id": "s",
            "site_id": "site",
            "collection_unit_id": "unit",
            "dataset_id": "dataset",
            "age_route": "no_typed_or_numeric_age",
            "screen_refusal_reasons": [
                "no_sample_owned_comparable_typed_age",
                "no_numeric_count_candidate",
            ],
        }
    ]
    dependencies = recorded_dependencies(tuple(rows))
    age = next(
        row
        for row in dependencies
        if row["mechanism"] == "age_screen:no_typed_or_numeric_age"
    )
    count = next(
        row for row in dependencies if row["mechanism"] == "no_numeric_count_candidate"
    )
    assert age["affected_samples"] == count["affected_samples"] == 1
    assert age["samples_with_other_unresolved_requirements"] == 1
    assert age["recovered_samples"] is None
    assert any(
        row["mechanism"] == "source_use_rights" and row["status"] == "not_assessed"
        for row in dependencies
    )
    assert any(
        row["mechanism"] == "pollen_count_balance" and row["status"] == "not_assessed"
        for row in dependencies
    )
