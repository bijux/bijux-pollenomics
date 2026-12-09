"""Expose native dating observations without interpreting their age scales."""

from collections import defaultdict
from math import isfinite
from typing import Any


def dating_control_review(controls: list[dict[str, Any]]) -> dict[str, Any]:
    """Retain source observations and flag descending reported radiocarbon ages."""
    observations = []
    depths: dict[float, list[int]] = defaultdict(list)
    radiocarbon: dict[float, list[tuple[int, float]]] = defaultdict(list)
    for item in controls:
        measurement = item["geochron"]
        depth = item.get("depth")
        control_id = item["chroncontrolid"]
        observations.append(
            {
                "control_id": control_id,
                "depth_cm": depth,
                "thickness_cm": item.get("thickness"),
                "measurement": {
                    "id": measurement.get("geochronid"),
                    "type": measurement.get("geochrontype"),
                    "age": measurement.get("geochronage"),
                    "age_type": measurement.get("agetype"),
                    "error_younger": measurement.get("geochronerroryounger"),
                    "error_older": measurement.get("geochronerrorolder"),
                    "material": measurement.get("geochronmaterialdated"),
                    "lab_number": measurement.get("labnumber"),
                },
                "control": {
                    "type": item.get("chroncontroltype"),
                    "age": item.get("chroncontrolage"),
                    "limit_younger": item.get("agelimityounger"),
                    "limit_older": item.get("agelimitolder"),
                },
            }
        )
        if (
            isinstance(depth, (int, float))
            and not isinstance(depth, bool)
            and isfinite(depth)
        ):
            depths[depth].append(control_id)
            age = measurement.get("geochronage")
            if (
                measurement.get("geochrontype") == "Carbon-14"
                and measurement.get("agetype") == "Radiocarbon years BP"
                and type(age) in (int, float)
                and isfinite(age)
            ):
                radiocarbon[depth].append((control_id, age))
    ordered_depths = sorted(radiocarbon)
    inversions = [
        {"shallower_control_id": earlier_id, "deeper_control_id": later_id}
        for shallow, deep in zip(ordered_depths, ordered_depths[1:], strict=False)
        for earlier_id, earlier_age in radiocarbon[shallow]
        for later_id, later_age in radiocarbon[deep]
        if later_age < earlier_age
    ]
    return {
        "observations": observations,
        "same_depth_groups": [
            {"depth_cm": depth, "control_ids": sorted(ids)}
            for depth, ids in sorted(depths.items())
            if len(ids) > 1
        ],
        "radiocarbon_age_inversions": inversions,
        "interpretation": "Reported radiocarbon ages only; not calibrated sample bounds or a fitted chronology.",
    }
