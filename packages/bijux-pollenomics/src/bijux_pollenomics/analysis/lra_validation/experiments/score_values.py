"""Shared descriptive observation decoding; no source or outcome-access authority."""

from __future__ import annotations

from ..contracts import ValidationRefusal, finite_number
from ..metrics import PollenDevianceProfile, score_pollen, score_vegetation
from .configuration import object_mapping


def retained_deviance_profile(scientific: dict[str, object]) -> PollenDevianceProfile:
    """Select the arithmetic declared by an authenticated score product."""
    profile = scientific.get("pollen_deviance_profile", "source-compatible-f2c3fd6d")
    if profile == "bounded-decimal":
        return "bounded-decimal"
    if profile == "source-compatible-f2c3fd6d":
        return "source-compatible-f2c3fd6d"
    raise ValidationRefusal(
        "retained_score_mismatch", "Unknown pollen deviance arithmetic profile"
    )


def score_observation(
    target: str,
    prediction: dict[str, object],
    outcome: dict[str, object] | None,
    *,
    deviance_profile: PollenDevianceProfile = "bounded-decimal",
) -> dict[str, object]:
    if outcome is None:
        return {
            "status": "missing_observation",
            "mae_fraction": None,
            "reason": "target_not_supplied",
        }
    expected_unit = "fraction" if target == "vegetation_cover" else "count"
    unit_field = "vegetation_unit" if target == "vegetation_cover" else "pollen_unit"
    value_field = (
        "vegetation_fraction" if target == "vegetation_cover" else "pollen_count"
    )
    prediction_field = (
        "vegetation_fraction" if target == "vegetation_cover" else "pollen_fraction"
    )
    if outcome[unit_field] != expected_unit:
        raise ValidationRefusal("observation_unit_mismatch", target)
    if outcome[value_field] is None:
        return {
            "status": "missing_observation",
            "mae_fraction": None,
            "reason": "target_not_supplied",
        }
    predicted = {
        key: finite_number(value)
        for key, value in object_mapping(
            prediction[prediction_field], "prediction"
        ).items()
    }
    observed = object_mapping(outcome[value_field], value_field)
    if target == "vegetation_cover":
        values = {
            key: None if value is None else finite_number(value)
            for key, value in observed.items()
        }
        return score_vegetation(predicted, values).as_dict()
    counts: dict[str, int | None] = {}
    for key, value in observed.items():
        if value is not None and (
            isinstance(value, bool) or not isinstance(value, int)
        ):
            raise ValidationRefusal("invalid_pollen_counts", key)
        counts[key] = value
    return score_pollen(predicted, counts, deviance_profile=deviance_profile).as_dict()
