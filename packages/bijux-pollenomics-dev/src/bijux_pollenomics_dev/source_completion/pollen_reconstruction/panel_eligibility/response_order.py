"""Compare two group-response orders without qualifying a vegetation group."""

from __future__ import annotations

from fractions import Fraction
from typing import Any

_PROXY, _REFERENCE = "Cerealia-t", "Poaceae"


def _group_share(group: Fraction, remaining: Fraction) -> Fraction:
    return group / (group + remaining)


def compare_order(case: dict[str, Any]) -> dict[str, Any]:
    """Use exact represented counts and responses for two declared scenario axes."""
    targets = case["parameter_taxa"]
    first, second = targets.index(_PROXY), targets.index(_REFERENCE)
    window = next(
        row
        for row in case["results"]
        if (row["younger_cal_bp"], row["older_cal_bp_exclusive"]) == (0, 100)
    )
    counts = window["hypothesized_panel_counts"][0]
    ppe = case["parameter_ppe"]
    combined_count = counts[first] + counts[second]
    checks = []
    for response in case["response"]:
        factors = response["factors"][0]
        responses = [
            Fraction(str(p)) * Fraction(str(k))
            for p, k in zip(ppe, factors, strict=True)
        ]
        weights = [
            Fraction(n) / response
            for n, response in zip(counts, responses, strict=True)
        ]
        rest = sum(
            (weight for i, weight in enumerate(weights) if i not in (first, second)),
            Fraction(),
        )
        usable = weights[first] + weights[second]
        premature = Fraction(combined_count) / responses[second]
        equal_separate = Fraction(counts[first]) / responses[second] + weights[second]
        separate_share = _group_share(usable, rest)
        grouped_share = _group_share(premature, rest)
        equal_separate_share = _group_share(equal_separate, rest)
        checks.append(
            {
                "transport_profile": response["profile"],
                "separate_response_share": str(separate_share),
                "premature_common_response_share": str(grouped_share),
                "difference_percentage_points": float(
                    100 * (separate_share - grouped_share)
                ),
                "equal_response_control": equal_separate_share == grouped_share,
            }
        )
    return {
        "window_cal_bp1950": [0, 100],
        "targets": [_PROXY, _REFERENCE],
        "scenario_input_counts": [counts[first], counts[second]],
        "scope": "Exact represented-input arithmetic on the conditional axes. The two axes do not define a qualified ecological grouping, Open Land or cereal fraction.",
        "profiles": checks,
    }
