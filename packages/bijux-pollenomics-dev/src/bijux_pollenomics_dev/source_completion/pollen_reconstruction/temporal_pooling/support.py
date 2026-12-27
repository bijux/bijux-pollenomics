"""Check shared support before comparing temporal pooling estimands."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any


def assess_support(windows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Refuse unequal target or model support before any LOVE calculation.

    This checks a supplied comparison request, not scientific approval of the
    supplied identifiers. Intervals are half-open calendar-year BP bounds.
    """
    if len(windows) != 2:
        return {"status": "refused", "reason": "two_subwindows_required"}
    shared = ("target", "taxonomy", "regional_input", "parameters", "geometry")
    for key in shared:
        if not isinstance(windows[0].get(key), str) or not windows[0][key]:
            return {"status": "refused", "reason": f"missing_{key}"}
        if windows[0][key] != windows[1].get(key):
            return {"status": "refused", "reason": f"different_{key}"}
    for row in windows:
        if row.get("chronology_status") != "qualified_for_requested_comparison":
            return {"status": "refused", "reason": "chronology_not_qualified"}
        if row.get("count_status") != "compatible_for_requested_comparison":
            return {"status": "refused", "reason": "counts_not_qualified"}
        lower, upper = row.get("lower_cal_bp"), row.get("upper_cal_bp")
        if (
            type(lower) is not int
            or type(upper) is not int
            or lower < 0
            or lower >= upper
        ):
            return {"status": "refused", "reason": "invalid_window_bounds"}
    ordered = sorted(windows, key=lambda item: item["lower_cal_bp"])
    if ordered[0]["upper_cal_bp"] != ordered[1]["lower_cal_bp"]:
        return {"status": "refused", "reason": "noncontiguous_windows"}
    widths = [row["upper_cal_bp"] - row["lower_cal_bp"] for row in windows]
    total = sum(widths)
    return {
        "status": "support_declarations_consistent",
        "duration_weights": [width / total for width in widths],
        "scope": "declarations_only_not_source_or_model_admission",
    }
