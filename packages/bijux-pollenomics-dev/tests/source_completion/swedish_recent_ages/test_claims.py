"""Signed source ages remain separate from chronology and model admission."""

from copy import deepcopy

import pytest

from bijux_pollenomics.collection.sources.neotoma.relational.chronology import (
    age_temporal_posture,
)
from bijux_pollenomics_dev.source_completion.swedish_recent_ages.claims import (
    classify_claim,
)


def claim(
    point: object,
    younger: object,
    older: object,
    age_type: str = "Calibrated radiocarbon years BP",
) -> dict[str, object]:
    native = {
        "age": point,
        "ageyounger": younger,
        "ageolder": older,
        "agetype": age_type,
    }
    posture = age_temporal_posture(native)
    return {
        "source_payload": native,
        "source_age_type": age_type,
        "source_age_unit": "year",
        "source_age_value": point,
        "source_age_younger": younger,
        "source_age_older": older,
        "comparability_status": posture["comparability_status"],
        "calibration_status": posture["calibration_status"],
        "admission_reason": posture["reason_code"],
        "younger_bp": posture["younger_bp"],
        "older_bp": posture["older_bp"],
        "refusal_reason": posture["reason_code"]
        if posture["comparability_status"] == "refused"
        else None,
    }


@pytest.mark.parametrize(
    ("point", "younger", "older", "expected"),
    [
        (-7.4, None, None, "negative_source_point"),
        (19, -1, 30, "nonnegative_point_crossing_zero"),
        (0, 0, 0, "nonnegative_source_point"),
        (74, None, None, "nonnegative_source_point"),
        (130, None, None, "nonnegative_source_point"),
        (185, None, None, "nonnegative_source_point"),
        (1, 2, -1, "unresolved_source_interval"),
        (True, None, None, "unresolved_source_interval"),
    ],
)
def test_source_points_and_intervals_remain_distinct(
    point: object, younger: object, older: object, expected: str
) -> None:
    assert classify_claim(claim(point, younger, older)) == expected


def test_radiocarbon_is_not_given_calendar_windows() -> None:
    assert (
        classify_claim(claim(-7.4, None, None, "Radiocarbon years BP"))
        == "unresolved_calendar_basis"
    )


def test_native_payload_and_posture_must_correspond() -> None:
    original = claim(-7.4, None, None)
    changed = deepcopy(original)
    changed["source_age_value"] = 0
    with pytest.raises(ValueError, match="native payload"):
        classify_claim(changed)
    changed = deepcopy(original)
    changed["refusal_reason"] = None
    with pytest.raises(ValueError, match="posture"):
        classify_claim(changed)
    changed = deepcopy(original)
    changed["younger_bp"] = 0
    with pytest.raises(ValueError, match="posture"):
        classify_claim(changed)
