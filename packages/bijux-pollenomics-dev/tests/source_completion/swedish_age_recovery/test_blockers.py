"""Shared source decisions are counted once and do not imply full recovery."""

import pytest

from bijux_pollenomics_dev.source_completion.swedish_age_recovery.blockers import (
    EvidenceDependency,
    describe_dependencies,
)


def test_shared_regional_dependency_and_other_missing_input_are_not_double_counted():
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
def test_incomplete_dependency_roster_is_refused(kind):
    item = EvidenceDependency("age", "chronology", "unresolved", "chronology review")
    samples = [{"sample_id": "s", "site_id": "site", "required_dependencies": ["age"]}]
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
