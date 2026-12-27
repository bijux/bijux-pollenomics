"""Independent fixed-effort models with explicit source prerequisites."""

from __future__ import annotations

import math
from typing import Any

from .reporting import ReportingConvention


def binomial_detection(proportion: float, trials: int) -> float:
    """Independent fixed trials, not a cultivated-area or source-effort estimate."""
    if (
        type(proportion) not in (int, float)
        or not math.isfinite(proportion)
        or not 0 <= proportion <= 1
    ):
        raise ValueError("A finite non-Boolean proportion in [0,1] is required")
    if type(trials) is not int or not 0 < trials <= 1_000_000_000:
        raise ValueError(
            "Independent fixed trials must be an integer in [1,1000000000]"
        )
    if proportion in (0, 1):
        return float(proportion)
    return -math.expm1(trials * math.log1p(-proportion))


def assess_effort(
    proportion: float | None, convention: ReportingConvention | None
) -> dict[str, Any]:
    """Do not estimate detection from a reported subtotal or missing protocol."""
    if (
        convention is None
        or not convention.measured
        or not convention.complete_target_list
    ):
        return {
            "status": "unavailable_reporting_protocol",
            "probability": None,
            "eligible_trials": None,
        }
    if convention.independent_trials is None:
        return {
            "status": "unavailable_independent_counting_effort",
            "probability": None,
            "eligible_trials": None,
        }
    if proportion is None:
        return {
            "status": "unavailable_target_proportion",
            "probability": None,
            "eligible_trials": convention.independent_trials,
        }
    return {
        "status": "conditional_independent_binomial",
        "probability": binomial_detection(proportion, convention.independent_trials),
        "eligible_trials": convention.independent_trials,
    }
