"""Conditional detection and estimation under explicit counting stopping rules."""

from __future__ import annotations

import math
from typing import TypedDict


class Outcome(TypedDict):
    """Moments of the reported sample fraction on its defined sample space."""

    rule: str
    detection: float
    mean_fraction: float
    bias: float
    standard_deviation: float
    expected_count: float
    expected_count_unconditional: float
    undefined_probability: float


def _input(probability: float, cap: int, expected_area_count: float) -> None:
    """Refuse inputs outside the bounded numerical model."""
    if (
        isinstance(probability, bool)
        or not isinstance(probability, (int, float))
        or not math.isfinite(probability)
        or not (probability in (0, 1) or 1e-9 <= probability <= 1 - 1e-9)
        or type(cap) is not int
        or not 1 <= cap <= 10000
        or isinstance(expected_area_count, bool)
        or not isinstance(expected_area_count, (int, float))
        or not math.isfinite(expected_area_count)
        or not 1e-6 <= expected_area_count <= 200
    ):
        raise ValueError("Probability, counting cap or area intensity outside model")


def compare_stopping_rules(
    probability: float, cap: int, expected_area_count: float
) -> tuple[Outcome, Outcome, Outcome]:
    """Return fixed-count, Poisson-area and capped first-detection moments.

    Each encountered grain has an independent constant target probability. For
    fixed area the total grain count is Poisson with the supplied mean; moments
    and detection condition on a nonempty count; the unconditional effort is also
    reported separately. Adaptive counting stops on the
    first target or at the fixed cap, using the observed target count divided by
    the total counted. These are controlled models, not source protocols.
    """
    _input(probability, cap, expected_area_count)
    p = float(probability)
    q = 1.0 - p
    log_no_hit = math.log1p(-p) if p < 1 else -math.inf
    detection = -math.expm1(cap * log_no_hit)
    fixed: Outcome = {
        "rule": "fixed_count",
        "detection": detection,
        "mean_fraction": p,
        "bias": 0.0,
        "standard_deviation": math.sqrt(p * q / cap),
        "expected_count": float(cap),
        "expected_count_unconditional": float(cap),
        "undefined_probability": 0.0,
    }
    terms = [p] + [p * math.exp(log_no_hit * index) for index in range(1, cap)]
    first_mean = math.fsum(weight / index for index, weight in enumerate(terms, 1))
    first_square = math.fsum(weight / index**2 for index, weight in enumerate(terms, 1))
    adaptive: Outcome = {
        "rule": "first_detection_or_cap",
        "detection": detection,
        "mean_fraction": first_mean,
        "bias": first_mean - p,
        "standard_deviation": math.sqrt(max(0.0, first_square - first_mean**2)),
        "expected_count": 1.0
        + math.fsum(math.exp(log_no_hit * index) for index in range(1, cap)),
        "expected_count_unconditional": 1.0
        + math.fsum(math.exp(log_no_hit * index) for index in range(1, cap)),
        "undefined_probability": 0.0,
    }
    lam = float(expected_area_count)
    zero = math.exp(-lam)
    weight = zero
    reciprocal: list[float] = []
    for count in range(1, 2000):
        weight *= lam / count
        reciprocal.append(weight / count)
    nonempty = -math.expm1(-lam)
    area: Outcome = {
        "rule": "fixed_area_poisson",
        "detection": -math.expm1(-lam * p) / nonempty,
        "mean_fraction": p,
        "bias": 0.0,
        "standard_deviation": math.sqrt(p * q * math.fsum(reciprocal) / nonempty),
        "expected_count": lam / nonempty,
        "expected_count_unconditional": lam,
        "undefined_probability": zero,
    }
    return fixed, area, adaptive
