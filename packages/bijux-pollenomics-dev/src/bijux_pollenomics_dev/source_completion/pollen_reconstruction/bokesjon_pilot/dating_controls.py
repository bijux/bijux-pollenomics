"""Expose native dating observations without interpreting their age scales."""

from collections import defaultdict
from math import isfinite
from typing import Any


def _pilot_depth_brackets(controls: list[dict[str, Any]]) -> dict[str, Any]:
    """Locate observed control centres around the declared pilot depths."""
    eligible: list[tuple[float, int]] = []
    for item in controls:
        measurement = item["geochron"]
        depth, identifier = item.get("depth"), item.get("chroncontrolid")
        if (
            isinstance(depth, (int, float))
            and not isinstance(depth, bool)
            and isfinite(depth)
            and type(identifier) is int
            and measurement.get("geochrontype") == "Carbon-14"
            and measurement.get("agetype") == "Radiocarbon years BP"
            and measurement.get("geochronmaterialdated")
            == "terrestrial plant macroremains"
        ):
            eligible.append((depth, identifier))

    def bracket(omitted: int | None) -> dict[str, Any] | None:
        if omitted is not None and sum(i == omitted for _, i in eligible) != 1:
            return None
        kept = [(d, i) for d, i in eligible if i != omitted]
        if any(290 <= d <= 305 for d, _ in kept):
            return None
        shallower = [d for d, _ in kept if d < 290]
        deeper = [d for d, _ in kept if d > 305]
        if not shallower or not deeper:
            return None
        low, high = max(shallower), min(deeper)
        return {
            "shallower": {
                "depth_cm": low,
                "control_ids": sorted(i for d, i in kept if d == low),
            },
            "deeper": {
                "depth_cm": high,
                "control_ids": sorted(i for d, i in kept if d == high),
            },
        }

    full = bracket(None)
    expected = {
        "shallower": {"depth_cm": 287.5, "control_ids": [117457]},
        "deeper": {"depth_cm": 312.5, "control_ids": [117458]},
    }
    verified = full == expected and all(
        sum(i == target for _, i in eligible) == 1 for target in (117457, 117458)
    )
    shallow_omission = bracket(117457) if verified else None
    deep_omission = bracket(117458) if verified else None
    if shallow_omission != {
        "shallower": {"depth_cm": 267.5, "control_ids": [117454, 117456]},
        "deeper": expected["deeper"],
    }:
        shallow_omission = None
    if deep_omission != {
        "shallower": expected["shallower"],
        "deeper": {"depth_cm": 317.5, "control_ids": [117459]},
    }:
        deep_omission = None
    return {
        "sample_depths_cm": [290, 300, 305],
        "selection": "Carbon-14, radiocarbon years BP, terrestrial plant macroremains; control depth centres",
        "neighbor_identity_verified": verified,
        "full": full if verified else None,
        "omit_117457": shallow_omission,
        "omit_117458": deep_omission,
        "alternative_fit": {
            "status": "not_run",
            "inputs_not_supplied": [
                "calibration_curve_and_version",
                "fitting_method_and_version",
                "control_eligibility_and_exclusions",
                "replicate_depth_handling",
                "depth_support_and_extrapolation_policy",
                "qualified_chronology_review",
            ],
            "scope": "A qualified alternative fit requires these declared inputs; the depth screen is not a fit.",
        },
        "interpretation": "Observed depth brackets only; no fit, calibration, sample-age bounds or membership change.",
    }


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
        "pilot_depth_brackets": _pilot_depth_brackets(controls),
        "same_depth_groups": [
            {"depth_cm": depth, "control_ids": sorted(ids)}
            for depth, ids in sorted(depths.items())
            if len(ids) > 1
        ],
        "radiocarbon_age_inversions": inversions,
        "interpretation": "Reported radiocarbon ages only; not calibrated sample bounds or a fitted chronology.",
    }
