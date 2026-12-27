"""Check that incompatible requests never acquire pooled numerical results."""

from copy import deepcopy

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.temporal_pooling.support import (
    assess_support,
)


def request() -> list[dict[str, object]]:
    """Return synthetic declarations, not a source qualification."""
    shared = {
        "target": "synthetic-core",
        "taxonomy": "synthetic-panel",
        "regional_input": "synthetic-region",
        "parameters": "example-ppe",
        "geometry": "example-lake",
        "chronology_status": "qualified_for_requested_comparison",
        "count_status": "compatible_for_requested_comparison",
    }
    return [
        {**shared, "lower_cal_bp": 100, "upper_cal_bp": 225},
        {**shared, "lower_cal_bp": 225, "upper_cal_bp": 350},
    ]


def test_consistent_declarations_only_yield_weights() -> None:
    result = assess_support(request())
    assert result["duration_weights"] == [0.5, 0.5]
    assert result["scope"] == "declarations_only_not_source_or_model_admission"


@pytest.mark.parametrize(
    "field", ["target", "taxonomy", "regional_input", "parameters", "geometry"]
)
def test_incompatible_context_is_refused(field: str) -> None:
    rows = request()
    rows[1][field] = "different"
    assert assess_support(rows) == {"status": "refused", "reason": f"different_{field}"}


def test_unqualified_and_invalid_windows_are_refused() -> None:
    rows = request()
    rows[1]["chronology_status"] = "unknown"
    assert assess_support(rows)["reason"] == "chronology_not_qualified"
    rows = request()
    rows[0]["count_status"] = "insufficient"
    assert assess_support(rows)["reason"] == "counts_not_qualified"
    rows = request()
    rows[0]["upper_cal_bp"] = True
    assert assess_support(rows)["reason"] == "invalid_window_bounds"
    rows = request()
    rows[1]["lower_cal_bp"] = 226
    assert assess_support(rows)["reason"] == "noncontiguous_windows"
    assert assess_support(deepcopy(rows[:1]))["reason"] == "two_subwindows_required"
