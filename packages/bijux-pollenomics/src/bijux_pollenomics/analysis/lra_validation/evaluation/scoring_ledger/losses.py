"""Exact policy comparisons on declared decimal fractions and observed counts."""

from __future__ import annotations

from collections.abc import Mapping
from fractions import Fraction
from statistics import mean


def exact_mae_pp(
    prediction: Mapping[str, float],
    observation: Mapping[str, float],
    *,
    counts: bool,
) -> Fraction:
    """Keep decimal input precision and the integer denominator until comparison."""
    observed = {taxon: Fraction(str(value)) for taxon, value in observation.items()}
    denominator = sum(observed.values(), Fraction()) if counts else Fraction(1)
    return 100 * mean(
        abs(Fraction(str(value)) - observed[taxon] / denominator)
        for taxon, value in prediction.items()
    )
