"""Exact conditional coverage bounds for two retained synthetic Wald cases."""

from __future__ import annotations

import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import subprocess
from typing import Any

from .counting_coverage import PROTOCOL_SHA256

PROTOCOL = Path("data/synthetic-validation/finite-count-coverage/protocol.json")
RARE_CASE = "rare_alnus_matched_counting"
WRONG_RESPONSE_CASE = "uniform_alnus_transport_misspecified"
REPORT_DENOMINATOR = 100_000_000


def _conditional_law(
    responses: list[list[Fraction]], truth: list[Fraction]
) -> list[list[Fraction]]:
    """Normalize the exact generating response on each fixed site."""
    law = []
    for row in responses:
        mass = [a * b for a, b in zip(row, truth, strict=True)]
        total = sum(mass)
        if total <= 0:
            raise ValueError("Synthetic site has no positive response mass")
        law.append([x / total for x in mass])
    return law


def _upper(unrounded: Fraction) -> dict[str, int]:
    """Round the proved rational upper bound outwards for the receipt."""
    return {
        "upperNumerator": math.ceil(unrounded * REPORT_DENOMINATOR),
        "upperDenominator": REPORT_DENOMINATOR,
    }


def _moment_payload(
    responses: list[list[Fraction]],
    truth: list[Fraction],
    efforts: list[int],
    target: int,
    response_multiplier: Fraction,
) -> tuple[dict[str, int], dict[str, str]]:
    """Bound the misspecified Wald event with a one-sided moment inequality."""
    cutoff = truth[target]
    law = _conditional_law(responses, truth)
    assumed = [
        [
            1 / (response * (response_multiplier if i == target else 1))
            for i, response in enumerate(site)
        ]
        for site in responses
    ]
    linear = [
        [factor * (cutoff - (i == target)) for i, factor in enumerate(site)]
        for site in assumed
    ]
    mean = Fraction()
    variance = Fraction()
    wald_variance_numerator = Fraction()
    for effort, increments, probabilities, correction in zip(
        efforts, linear, law, assumed, strict=True
    ):
        site_mean = sum(x * p for x, p in zip(increments, probabilities, strict=True))
        site_second = sum(
            x * x * p for x, p in zip(increments, probabilities, strict=True)
        )
        mean += effort * site_mean
        variance += effort * (site_second - site_mean**2)
        # For cover <= truth, drop the subtracted square in the multinomial
        # variance and use the largest possible squared gradient numerator.
        site_bound = max(
            factor if i == target else cutoff * factor
            for i, factor in enumerate(correction)
        )
        wald_variance_numerator += effort * site_bound**2
    threshold = Fraction(1, 5)
    z = Fraction.from_float(1.959963984540054)
    gap = mean - threshold
    if gap <= 0 or z**2 * wald_variance_numerator > threshold**2:
        raise ValueError("Wald interval has no certified positive concentration gap")
    upper = variance / (variance + gap**2)
    return (
        {
            "varianceNumerator": variance.numerator,
            "varianceDenominator": variance.denominator,
            "gapNumerator": gap.numerator,
            "gapDenominator": gap.denominator,
            **_upper(upper),
        },
        {
            "response_multiplier": str(response_multiplier),
            "linear_wald_threshold": str(threshold),
            "mean": str(mean),
            "variance": str(variance),
            "wald_squared_threshold_upper": str(z**2 * wald_variance_numerator),
        },
    )


def coverage_bounds(repository: Path, checker: Path) -> dict[str, Any]:
    """Bind the declared cases to the exact arithmetic checker and its output."""
    source = repository / PROTOCOL
    raw = source.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PROTOCOL_SHA256:
        raise ValueError("Synthetic counting coverage protocol identity differs")
    protocol = json.loads(raw, parse_float=Fraction)
    cases = {row["name"]: row for row in protocol["cases"]}
    truths = {
        row["name"]: [Fraction(x) for x in row["vector"]] for row in protocol["truths"]
    }
    axis = protocol["taxon_axis"]
    target = axis.index("Alnus.glutinosa")
    responses = [
        [
            Fraction(k) * Fraction(p)
            for k, p in zip(site, protocol["source_ppe"], strict=True)
        ]
        for site in protocol["fixed_deposition"]
    ]
    efforts = protocol["fixed_panel_totals"]
    rare = truths[cases[RARE_CASE]["truth"]]
    wrong = truths[cases[WRONG_RESPONSE_CASE]["truth"]]
    if (
        rare[target] <= 0
        or sum(rare) != 1
        or sum(wrong) != 1
        or cases[RARE_CASE]["assumed_deposition"] != "source_fixed_deposition"
        or cases[WRONG_RESPONSE_CASE]["assumed_deposition"]
        != "multiply_only_Alnus_column_by_1.5"
    ):
        raise ValueError("Unexpected conditional Wald case definition")
    probabilities = [row[target] for row in _conditional_law(responses, rare)]
    zero_probability = math.prod(
        (1 - probability) ** effort
        for effort, probability in zip(efforts, probabilities, strict=True)
    )
    zero = {
        "sites": [
            {
                "effort": effort,
                "successes": probability.numerator,
                "denominator": probability.denominator,
            }
            for effort, probability in zip(efforts, probabilities, strict=True)
        ],
        **_upper(1 - zero_probability),
    }
    moment, details = _moment_payload(responses, wrong, efforts, target, Fraction(3, 2))
    request = {"zero": zero, "moment": moment}
    checker = checker.resolve(strict=True)
    checker_digest = hashlib.sha256(checker.read_bytes()).hexdigest()
    result = subprocess.run(
        [str(checker)],
        input=json.dumps(request, sort_keys=True).encode(),
        capture_output=True,
        check=False,
        timeout=30,
    )
    if result.returncode != 0 or result.stdout != b"accepted\n":
        raise ValueError("The exact Wald coverage checker refused the source bounds")
    if (
        source.read_bytes() != raw
        or hashlib.sha256(checker.read_bytes()).hexdigest() != checker_digest
    ):
        raise ValueError(
            "Wald coverage protocol or checker changed during verification"
        )
    return {
        "schema": "pollenomics-synthetic-wald-coverage-bounds.v1",
        "protocol_sha256": PROTOCOL_SHA256,
        "checker_sha256": checker_digest,
        "site_ids": protocol["site_ids"],
        "taxon": axis[target],
        "cases": {RARE_CASE: zero, WRONG_RESPONSE_CASE: {**moment, **details}},
        "scope": (
            "Conditional independent fixed-total multinomial laws on represented "
            "protocol responses and exact Wald equations with zero PPE covariance. "
            "No rounded endpoint enclosure, simulation calibration or field coverage."
        ),
    }


def main() -> None:
    """Print the conditional coverage receipt from the pinned protocol."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True, type=Path)
    parser.add_argument("--checker", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(coverage_bounds(args.repository, args.checker), indent=2))


if __name__ == "__main__":
    main()
