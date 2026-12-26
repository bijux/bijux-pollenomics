"""Conditional source-screen priorities do not imply scientific recovery."""

from bijux_pollenomics_dev.source_completion.swedish_age_recovery.blockers import (
    EvidenceDependency,
    describe_dependencies,
    recorded_dependencies,
)


def test_shared_items_and_other_screen_refusals_are_counted_once() -> None:
    dependencies = [
        EvidenceDependency("age", "age", "unresolved", "age owner"),
        EvidenceDependency("count", "count", "unresolved", "count owner"),
        EvidenceDependency(
            "future", "admission", "not_assessed", "owner", "future_admission"
        ),
    ]
    rows = [
        {
            "sample_id": "a",
            "site_id": "one",
            "site_loss": "complete",
            "required_dependencies": ["age", "future"],
        },
        {
            "sample_id": "b",
            "site_id": "one",
            "site_loss": "complete",
            "required_dependencies": ["age", "future"],
        },
        {
            "sample_id": "c",
            "site_id": "two",
            "site_loss": "partial",
            "required_dependencies": ["age", "future"],
        },
        {
            "sample_id": "d",
            "site_id": "three",
            "site_loss": "complete",
            "required_dependencies": ["age", "count", "future"],
        },
    ]
    result = describe_dependencies(rows, dependencies)
    assert result == describe_dependencies(
        list(reversed(rows)), list(reversed(dependencies))
    )
    by_id = {row["dependency_id"]: row for row in result}
    assert by_id["age"]["affected_samples"] == 4
    assert by_id["age"]["conditional_screen_samples_upper_bound"] == 3
    assert by_id["age"]["conditional_new_screen_sites_upper_bound"] == 1
    assert by_id["age"]["screen_priority_rank"] == 1
    assert by_id["count"]["conditional_screen_samples_upper_bound"] == 0
    assert by_id["future"]["screen_priority_rank"] is None
    for field in (
        "recovered_samples",
        "coverage_gain",
        "independent_basins",
        "recent_paired_windows",
        "regions",
        "acquisition_cost",
    ):
        assert by_id["age"][field] is None


def test_unknown_site_loss_does_not_gain_a_site_rank() -> None:
    dependency = EvidenceDependency("age", "age", "unresolved", "owner")
    row = {"sample_id": "s", "site_id": "site", "required_dependencies": ["age"]}
    result = describe_dependencies([row], [dependency])[0]
    assert result["conditional_screen_samples_upper_bound"] == 1
    assert result["conditional_new_screen_sites_upper_bound"] is None
    assert result["screen_priority_rank"] is None


def test_private_source_use_does_not_resolve_scientific_admission() -> None:
    row = {
        "sample_id": "s",
        "site_id": "site",
        "collection_unit_id": "unit",
        "dataset_id": "dataset",
        "age_route": "unknown",
        "screen_refusal_reasons": ["no_sample_owned_comparable_typed_age"],
    }
    result = recorded_dependencies(
        (row,),
        site_losses={"site": "complete"},
        privately_authorized_datasets={"dataset"},
    )
    by_mechanism = {item["mechanism"]: item for item in result}
    assert by_mechanism["source_use_rights"]["status"] == "resolved"
    assert by_mechanism["source_use_rights"]["role"] == "future_admission"
    assert by_mechanism["source_use_rights"]["scientific_owner"].endswith("/2127")
    assert by_mechanism["chronology_selection"]["status"] == "not_assessed"
    assert (
        by_mechanism["age_screen:unknown"]["conditional_new_screen_sites_upper_bound"]
        == 1
    )
