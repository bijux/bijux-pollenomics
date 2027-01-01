"""Declared missingness and partition assumptions require actual Boolean consent."""

from typing import cast

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.panel_eligibility.coverage import (
    _source_target_observations,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_parameter_transfer.mapping import (
    scenario_input,
)


@pytest.mark.parametrize(
    "field", ["sparse_zero_hypothesis", "mutually_exclusive_partition_hypothesis"]
)
@pytest.mark.parametrize("value", [False, 1, "true", "false", None])
def test_hypotheses_require_explicit_boolean_true(field: str, value: object) -> None:
    with pytest.raises(ValueError, match="hypothesis"):
        scenario_input(
            {"counts": {"Alnus": 1}, "reported_pollen_NISP_sum": 1},
            {"Alnus": "Alnus"},
            ["Alnus"],
            sparse_zero_hypothesis=cast(
                bool, value if field == "sparse_zero_hypothesis" else True
            ),
            mutually_exclusive_partition_hypothesis=cast(
                bool,
                value if field == "mutually_exclusive_partition_hypothesis" else True,
            ),
        )


def test_explicit_assumptions_preserve_unreported_and_observed_zero() -> None:
    result = scenario_input(
        {"counts": {"Alnus": 0}, "reported_pollen_NISP_sum": 0},
        {"Alnus": "Alnus", "Betula": "Betula"},
        ["Alnus", "Betula"],
        sparse_zero_hypothesis=True,
        mutually_exclusive_partition_hypothesis=True,
    )
    assert result["actual_explicit_zero_rows"] == 1
    assert result["actual_selected_source_name_presence"] == [True, False]
    assert result["assumed_zero_source_cells"] == 1
    assert result["source_measurement_complete_claimed"] is False


def test_observation_status_distinguishes_omission_from_explicit_zero() -> None:
    routes = {"grass": "grass", "cereal_a": "cereal", "cereal_b": "cereal"}

    def status(counts: dict[str, int]) -> list[str]:
        result = scenario_input(
            {"counts": counts, "reported_pollen_NISP_sum": sum(counts.values())},
            routes,
            ["cereal", "grass"],
            sparse_zero_hypothesis=True,
            mutually_exclusive_partition_hypothesis=True,
        )
        return cast(list[str], result["reported_target_observation_status"])

    assert status({"grass": 10}) == ["unreported", "reported_positive"]
    assert status({"grass": 10, "cereal_a": 0}) == [
        "partially_reported",
        "reported_positive",
    ]
    assert status({"grass": 10, "cereal_a": 0, "cereal_b": 0}) == [
        "reported_zero",
        "reported_positive",
    ]
    assert status({"grass": 10, "cereal_a": 1, "cereal_b": 0}) == [
        "reported_positive",
        "reported_positive",
    ]


def test_support_audit_preserves_sample_target_ownership() -> None:
    result = _source_target_observations(
        [
            {"sample_id": 12, "counts": {"grass": 10}, "reported_nisp": 10},
            {
                "sample_id": 13,
                "counts": {"grass": 10, "cereal": 0},
                "reported_nisp": 10,
            },
        ],
        {"grass": "grass", "cereal": "cereal"},
    )
    assert result["target_axis"] == ["cereal", "grass"]
    assert result["samples"] == [
        {
            "sample_id": 12,
            "reported_target_observation_status": ["unreported", "reported_positive"],
        },
        {
            "sample_id": 13,
            "reported_target_observation_status": [
                "reported_zero",
                "reported_positive",
            ],
        },
    ]
