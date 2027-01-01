"""Declared missingness and partition assumptions require actual Boolean consent."""

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_parameter_transfer.mapping import (
    scenario_input,
)


@pytest.mark.parametrize(
    "field", ["sparse_zero_hypothesis", "mutually_exclusive_partition_hypothesis"]
)
@pytest.mark.parametrize("value", [False, 1, "true", "false", None])
def test_hypotheses_require_explicit_boolean_true(field: str, value: object) -> None:
    options = {
        "sparse_zero_hypothesis": True,
        "mutually_exclusive_partition_hypothesis": True,
    }
    options[field] = value
    with pytest.raises(ValueError, match="hypothesis"):
        scenario_input(
            {"counts": {"Alnus": 1}, "reported_pollen_NISP_sum": 1},
            {"Alnus": "Alnus"},
            ["Alnus"],
            **options,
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
