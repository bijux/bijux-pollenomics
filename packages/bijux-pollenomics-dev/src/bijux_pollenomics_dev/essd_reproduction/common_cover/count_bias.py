"""Exact finite-count inverse bias under an explicitly conditional binomial law.

The law treats the represented pollen probability and response factors as fixed.
It does not estimate an unknown sampling bias or establish ecological validity.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from fractions import Fraction
import json
from math import comb, lcm
from pathlib import Path
from typing import Any

from bijux_pollenomics_dev.ci.report_rebuild.artifact_paths import (
    require_absent_artifact_output,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_static_basin import (
    sources,
)

from . import cohort, conditional_adequacy

MAX_COUNT = 256
MAX_INPUT_BITS = 4096
MAX_WEIGHT_BITS = 32768


@dataclass(frozen=True)
class InverseExpectation:
    """Exact inverse at the supplied probability and its finite expectation."""

    plugin: Fraction
    expectation: Fraction

    @property
    def bias(self) -> Fraction:
        """Return expected inverse cover minus the plug-in inverse."""
        return self.expectation - self.plugin


def inverse_expectation(
    count: int,
    probability: Fraction,
    first_response: Fraction,
    second_response: Fraction,
) -> InverseExpectation:
    """Sum the exact binomial law; fractions denote the actual supplied values.

    Refuse zero effort, nonpositive factors, out-of-range probabilities and
    inputs outside the stated resource limits. No rounding is used in this sum.
    """
    if type(count) is not int or not 0 < count <= MAX_COUNT:
        raise ValueError("count must be a positive bounded integer")
    values = (probability, first_response, second_response)
    if any(type(value) is not Fraction for value in values):
        raise ValueError("probability and responses must be exact fractions")
    if any(
        max(abs(x.numerator).bit_length(), x.denominator.bit_length()) > MAX_INPUT_BITS
        for x in values
    ):
        raise ValueError("represented input exceeds the bit limit")
    if not 0 <= probability <= 1 or first_response <= 0 or second_response <= 0:
        raise ValueError("probability or response outside the fixed model")
    if (
        count
        * max(
            max(abs(x.numerator).bit_length(), x.denominator.bit_length())
            for x in values
        )
        > MAX_WEIGHT_BITS
    ):
        raise ValueError("binomial weight exceeds the bit limit")

    def inverse(successes: Fraction) -> Fraction:
        return (
            second_response
            * successes
            / (first_response * (1 - successes) + second_response * successes)
        )

    numerator = probability.numerator
    denominator = probability.denominator
    complement = denominator - numerator
    weights = [
        comb(count, k) * numerator**k * complement ** (count - k)
        for k in range(count + 1)
    ]
    mass = denominator**count
    if sum(weights) != mass:
        raise ArithmeticError("binomial weights do not conserve probability mass")
    expected = (
        sum(
            (weight * inverse(Fraction(k, count)) for k, weight in enumerate(weights)),
            Fraction(),
        )
        / mass
    )
    return InverseExpectation(inverse(probability), expected)


def _integer_certificate(
    count: int,
    probability: Fraction,
    first_response: Fraction,
    second_response: Fraction,
    expected: InverseExpectation,
) -> dict[str, Any]:
    """Exhibit the integer premises used by the constructive Lean theorems.

    The returned evidence checks the represented source values and finite
    weights. It is not a machine-checked Python-to-Lean refinement.
    """
    base = lcm(first_response.denominator, second_response.denominator)
    a = first_response.numerator * (base // first_response.denominator)
    b = second_response.numerator * (base // second_response.denominator)
    s, t = probability.numerator, probability.denominator
    denominators = [a * (count - k) + b * k for k in range(count + 1)]
    at_probability = a * (t - s) + b * s
    scale = lcm(*denominators, at_probability)
    shares = [(scale // d) * b * k for k, d in enumerate(denominators)]
    plugin = (scale // at_probability) * b * s
    weights = [comb(count, k) * s**k * (t - s) ** (count - k) for k in range(count + 1)]
    mass = t**count
    if not (
        scale > 0
        and all(
            share * d == scale * b * k
            for k, (share, d) in enumerate(zip(shares, denominators, strict=True))
        )
        and plugin * at_probability == scale * b * s
        and sum(weights) == mass
        and t * sum(k * w for k, w in enumerate(weights)) == count * s * mass
    ):
        raise ArithmeticError("constructive integer certificate premise differs")
    weighted_sum = sum(w * share for w, share in zip(weights, shares, strict=True))
    if (
        Fraction(plugin, scale) != expected.plugin
        or Fraction(weighted_sum, scale * mass) != expected.expectation
    ):
        raise ArithmeticError("integer certificate differs from finite fraction sum")
    return {
        "response_integers": [str(a), str(b)],
        "common_scale": str(scale),
        "inverse_outcomes": [str(value) for value in shares],
        "inverse_at_probability": str(plugin),
        "unnormalized_weighted_sum": str(weighted_sum),
        "weight_total": str(mass),
    }


def evaluate_bus_source(repository: Path) -> dict[str, Any]:
    """Bind the 0–100 BP example to the maintained common-cover source reader."""
    repository = repository.absolute()
    if repository.resolve(strict=True) != repository:
        raise ValueError("physical repository required")
    revision = conditional_adequacy._revision(repository)
    loaded = cohort.load_count_groups(repository)
    rows = conditional_adequacy.evaluate(loaded)
    matches = [
        row
        for row in rows
        if row["window_younger_cal_bp"] == 0 and row["window_older_cal_bp"] == 100
    ]
    if len(matches) != 1 or matches[0]["status"] != "computed":
        raise ValueError("unique computed BUS window required")
    row = matches[0]
    first_count, second_count = row["bus_Betula"], row["bus_Ulmus"]
    count = first_count + second_count
    probability = Fraction(first_count, count)
    # These values are the binary64 products consumed by conditional_adequacy,
    # not the separately saved point-study response profile.
    first = Fraction.from_float(row["bus_response_Betula"])
    second = Fraction.from_float(row["bus_response_Ulmus"])
    result = inverse_expectation(count, probability, first, second)
    identities = []
    for pin in loaded["scientific_inputs"]:
        path = Path(pin["path"])
        relative = (
            str(path.relative_to(repository)) if path.is_absolute() else str(path)
        )
        sources.read_bound(repository, relative, pin)
        identities.append(
            {"path": relative, "bytes": pin["bytes"], "sha256": pin["sha256"]}
        )
    if conditional_adequacy._revision(repository) != revision:
        raise ValueError("consumed common-cover source changed during calculation")
    return {
        "common_cover_source_revision": revision,
        "source_identities": identities,
        "core": "BUS",
        "window_cal_bp": [0, 100],
        "counts": [first_count, second_count],
        "probability_exact": str(probability),
        "responses_binary64_exact": [str(first), str(second)],
        "plugin_exact": str(result.plugin),
        "expectation_exact": str(result.expectation),
        "bias_exact": str(result.bias),
        "integer_certificate": _integer_certificate(
            count, probability, first, second, result
        ),
        "interpretation": "conditional plug-in binomial law; not unknown sampling bias or ecological validation",
    }


def main() -> None:
    """Write the source-bound exact result to an absent artifact path."""
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    repository = args.repository.absolute()
    output = require_absent_artifact_output(repository, args.output)
    result = evaluate_bus_source(repository)
    with output.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2)
        handle.write("\n")


if __name__ == "__main__":
    main()
