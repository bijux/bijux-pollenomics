"""Read the original controls without conflating measured and model ages."""

import hashlib
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.dating_controls import (
    dating_control_review,
)


def test_retained_controls_keep_observations_and_report_order_conflicts() -> None:
    root = Path(__file__).resolve().parents[6]
    raw = (
        root
        / "data/neotoma/raw/bokesjon-core-sources/neotoma-geochronologic-download.json"
    ).read_bytes()
    assert (
        hashlib.sha256(raw).hexdigest()
        == "d308d535c1a8a4ed239cfd433df4feb44ee8efd54523861c4a86ca139f41b5bd"
    )
    document = json.loads(raw)
    chronologies = document["data"][0]["site"]["collectionunit"]["chronologies"]
    source = next(
        row["chronology"]
        for row in chronologies
        if row["chronology"]["chronologyid"] == 38422
    )
    result = dating_control_review(source["chroncontrols"])
    rows = result["observations"]
    assert len(rows) == 29
    assert sum(row["measurement"]["type"] == "Lead-210" for row in rows) == 12
    assert sum(row["measurement"]["type"] == "Carbon-14" for row in rows) == 17
    assert {group["depth_cm"] for group in result["same_depth_groups"]} == {
        247.5,
        267.5,
    }
    assert all(len(group["control_ids"]) == 2 for group in result["same_depth_groups"])
    assert (117460, 117461) in {
        (item["shallower_control_id"], item["deeper_control_id"])
        for item in result["radiocarbon_age_inversions"]
    }
    lead = next(row for row in rows if row["control_id"] == 117440)
    assert lead["measurement"]["age_type"] == "Calendar years AD/BC"
    assert lead["measurement"]["age"] == -26.1
    carbon = next(row for row in rows if row["control_id"] == 117458)
    assert carbon["measurement"]["age_type"] == "Radiocarbon years BP"
    assert carbon["measurement"]["age"] == 3180
    assert carbon["measurement"]["material"] == "terrestrial plant macroremains"
    assert carbon["depth_cm"] == 312.5 and carbon["thickness_cm"] == 5
    assert carbon["control"]["age"] == 3180


def test_inversion_compares_only_compatible_observed_ages() -> None:
    def control(identifier: int, depth: int, age: int, age_type: str) -> dict[str, Any]:
        return {
            "chroncontrolid": identifier,
            "depth": depth,
            "geochron": {
                "geochrontype": "Carbon-14",
                "agetype": age_type,
                "geochronage": age,
            },
        }

    controls = [
        control(1, 100, 2000, "Radiocarbon years BP"),
        control(2, 110, 1800, "Radiocarbon years BP"),
    ]
    assert dating_control_review(controls)["radiocarbon_age_inversions"] == [
        {"shallower_control_id": 1, "deeper_control_id": 2}
    ]
    controls[1]["geochron"]["agetype"] = "Calibrated radiocarbon years BP"
    assert dating_control_review(controls)["radiocarbon_age_inversions"] == []
    controls[1]["geochron"]["agetype"] = "Radiocarbon years BP"
    controls[1]["geochron"]["geochronage"] = 2200
    assert dating_control_review(controls)["radiocarbon_age_inversions"] == []


def test_pilot_depth_brackets_retain_omission_scenarios() -> None:
    root = Path(__file__).resolve().parents[6]
    source = json.loads(
        (
            root
            / "data/neotoma/raw/bokesjon-core-sources/neotoma-geochronologic-download.json"
        ).read_bytes()
    )
    chronologies = source["data"][0]["site"]["collectionunit"]["chronologies"]
    controls = next(
        row["chronology"]["chroncontrols"]
        for row in chronologies
        if row["chronology"]["chronologyid"] == 38422
    )
    review = dating_control_review(controls)["pilot_depth_brackets"]
    assert review["sample_depths_cm"] == [290, 300, 305]
    assert review["full"]["shallower"] == {"depth_cm": 287.5, "control_ids": [117457]}
    assert review["full"]["deeper"] == {"depth_cm": 312.5, "control_ids": [117458]}
    assert review["omit_117457"]["shallower"] == {
        "depth_cm": 267.5,
        "control_ids": [117454, 117456],
    }
    assert review["omit_117458"]["deeper"] == {
        "depth_cm": 317.5,
        "control_ids": [117459],
    }


def test_pilot_brackets_refuse_missing_omission_or_intervening_control() -> None:
    def control(identifier: int, depth: float) -> dict[str, Any]:
        return {
            "chroncontrolid": identifier,
            "depth": depth,
            "geochron": {
                "geochrontype": "Carbon-14",
                "agetype": "Radiocarbon years BP",
                "geochronmaterialdated": "terrestrial plant macroremains",
            },
        }

    controls = [control(117457, 287.5), control(117458, 312.5)]
    review = dating_control_review(controls)["pilot_depth_brackets"]
    assert review["full"] is not None
    assert review["omit_117457"] is None
    controls.append(control(123, 300))
    assert dating_control_review(controls)["pilot_depth_brackets"]["full"] is None


def test_pilot_brackets_refuse_moved_or_displaced_named_controls() -> None:
    import copy

    root = Path(__file__).resolve().parents[6]
    document = json.loads(
        (
            root
            / "data/neotoma/raw/bokesjon-core-sources/neotoma-geochronologic-download.json"
        ).read_bytes()
    )
    chronologies = document["data"][0]["site"]["collectionunit"]["chronologies"]
    source = next(
        row["chronology"]["chroncontrols"]
        for row in chronologies
        if row["chronology"]["chronologyid"] == 38422
    )
    for control_id, replacement_depth in ((117457, 280.0), (117458, 315.0)):
        controls = copy.deepcopy(source)
        next(row for row in controls if row["chroncontrolid"] == control_id)[
            "depth"
        ] = replacement_depth
        review = dating_control_review(controls)["pilot_depth_brackets"]
        assert review["full"] is None
        assert review["omit_117457"] is None
        assert review["omit_117458"] is None
        assert review["neighbor_identity_verified"] is False
    controls = copy.deepcopy(source)
    displaced = copy.deepcopy(
        next(row for row in source if row["chroncontrolid"] == 117457)
    )
    displaced["chroncontrolid"] = 123456
    displaced["depth"] = 288.0
    controls.append(displaced)
    review = dating_control_review(controls)["pilot_depth_brackets"]
    assert review["neighbor_identity_verified"] is False
    assert review["full"] is None
    assert review["omit_117457"] is None
    assert review["omit_117458"] is None


def test_pilot_review_names_missing_alternative_fit_inputs() -> None:
    review = dating_control_review([])["pilot_depth_brackets"]
    assert review["alternative_fit"]["status"] == "not_run"
    assert set(review["alternative_fit"]["inputs_not_supplied"]) == {
        "calibration_curve_and_version",
        "fitting_method_and_version",
        "control_eligibility_and_exclusions",
        "replicate_depth_handling",
        "depth_support_and_extrapolation_policy",
        "qualified_chronology_review",
    }


def test_omission_refuses_missing_or_duplicate_fallback_control() -> None:
    import copy

    root = Path(__file__).resolve().parents[6]
    source = json.loads(
        (
            root
            / "data/neotoma/raw/bokesjon-core-sources/neotoma-geochronologic-download.json"
        ).read_bytes()
    )
    chronologies = source["data"][0]["site"]["collectionunit"]["chronologies"]
    controls = next(
        row["chronology"]["chroncontrols"]
        for row in chronologies
        if row["chronology"]["chronologyid"] == 38422
    )
    without = [row for row in controls if row["chroncontrolid"] != 117454]
    duplicate = controls + [
        copy.deepcopy(next(row for row in controls if row["chroncontrolid"] == 117454))
    ]
    for invalid in (without, duplicate):
        review = dating_control_review(invalid)["pilot_depth_brackets"]
        assert review["full"] is not None
        assert review["omit_117457"] is None
