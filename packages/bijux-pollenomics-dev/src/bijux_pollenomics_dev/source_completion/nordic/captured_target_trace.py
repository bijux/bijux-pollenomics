"""Expose one validated Nordic target and its captured baseline contributors."""

from typing import Any

from .baseline_donor_removal import donor_removal_counterfactuals


def select_captured_target(
    target: tuple[str, str, int],
    *,
    expected: set[tuple[str, int]],
    refused: list[dict[str, Any]],
    methods_by_target: dict[tuple[str, int], dict[str, dict[str, Any]]],
    include_removal: bool,
) -> dict[str, object]:
    """Project a target only after its caller validates the complete capture."""
    country, site, bin_id = target
    key = (site, bin_id)
    if key not in expected:
        raise ValueError("Represented mixture target is outside the captured roster")
    trace: dict[str, object] = {"country": country, "site_id": site, "bin_id": bin_id}
    refusal = next(
        (row for row in refused if (row["site_id"], row["bin_id"]) == key), None
    )
    if refusal is not None:
        trace.update({"status": "refused", "reason": refusal["reason"]})
        return trace
    methods = methods_by_target[key]
    trace.update(
        {
            "status": "computed",
            "methods": {
                method: {
                    field: row[field]
                    for field in (
                        "taxon_axis",
                        "prediction_fractions",
                        "training_group_ids",
                        "baseline_contributors",
                    )
                }
                for method, row in sorted(methods.items())
            },
        }
    )
    if include_removal:
        trace["donor_removal"] = list(donor_removal_counterfactuals(methods))
    return trace
