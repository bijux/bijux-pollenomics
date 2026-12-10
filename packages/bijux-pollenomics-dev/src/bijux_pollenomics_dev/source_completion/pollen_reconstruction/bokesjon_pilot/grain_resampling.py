"""Finite two-taxon pollen-grain resampling under fixed model parameters."""

from __future__ import annotations

from fractions import Fraction
import math
from typing import Any

import numpy as np

from bijux_pollenomics_lra.reconstruction.draws import (
    _pollen_probabilities,
    rmultinom_reveals,
)
from bijux_pollenomics_lra.reconstruction.regional import REVEALS

_MAX_TOTAL = 675
_MAX_FACTOR_BITS = 128
_SCALE = 10**12


def _enclose(value: Fraction) -> dict[str, str]:
    """Enclose a nonnegative exact value on a fixed decimal grid."""
    if value < 0:
        raise ValueError("Nonnegative exact moment required")
    lower, remainder = divmod(value.numerator * _SCALE, value.denominator)
    upper = lower + bool(remainder)

    def decimal(number: int) -> str:
        return f"{number // _SCALE}.{number % _SCALE:012d}"

    return {"lower": decimal(lower), "upper": decimal(upper)}


def _factors(values: list[float]) -> list[Fraction]:
    if len(values) != 2 or any(not math.isfinite(x) or x <= 0 for x in values):
        raise ValueError("Two positive finite model factors required")
    result = [Fraction.from_float(float(value)) for value in values]
    if any(
        max(value.numerator.bit_length(), value.denominator.bit_length())
        > _MAX_FACTOR_BITS
        for value in result
    ):
        raise ValueError("Factor exceeds the bounded exact sensitivity profile")
    return result


def grain_resampling(
    counts: list[int], factors: list[float], ppe: list[float]
) -> dict[str, Any]:
    """Compare the finite binary64-probability working law with actual draws.

    This calculation is limited to a two-taxon panel of at most 675 grains.
    """
    if (
        len(counts) != 2
        or any(type(value) is not int or value < 0 for value in counts)
        or not 0 < sum(counts) <= _MAX_TOTAL
    ):
        raise ValueError(
            "Two nonnegative integer counts with bounded positive total required"
        )
    a, b = counts
    total = a + b
    alpha = _factors(ppe)
    deposition = _factors(factors)
    model_factors = [alpha[i] * deposition[i] for i in range(2)]
    source = np.asarray(counts, dtype=float)
    probability = _pollen_probabilities(source, float(total))
    p = Fraction.from_float(float(probability[0]))
    q = 1 - p
    if not 0 <= p <= 1 or (a > 0 and p == 0) or (b > 0 and q == 0):
        raise ValueError("Pollen probability loses source support")

    denominator = p.denominator**total
    p_numerator = p.numerator
    q_numerator = p.denominator - p_numerator
    mass = 0
    first_moment = Fraction()
    second_moment = Fraction()
    for first in range(total + 1):
        multiplicity = math.comb(total, first)
        weight = multiplicity * p_numerator**first * q_numerator ** (total - first)
        left = Fraction(first) / model_factors[0]
        right = Fraction(total - first) / model_factors[1]
        cover = 100 * left / (left + right)
        mass += weight
        first_moment += weight * cover
        second_moment += weight * cover * cover
    if mass != denominator:
        raise ValueError("Finite multinomial mass does not close")
    mean = first_moment / denominator
    variance = second_moment / denominator - mean * mean

    seed = 19
    size = 64
    observed = rmultinom_reveals(size, counts, rng=seed)
    reference = np.random.default_rng(seed).multinomial(total, probability, size=size)
    if observed.shape != (2, size) or not np.array_equal(
        observed, 100 * reference.T / total
    ):
        raise ValueError("Pollen draw orientation or seeded NumPy replay differs")
    ppe_draws = np.broadcast_to(np.asarray(ppe, dtype=float), (size, 2)).copy()
    samples = REVEALS(
        [0, *counts],
        n=size,
        ppes=[[ppe[0], 0], [ppe[1], 0]],
        deposition=factors,
        ppe_draws=ppe_draws,
        rng=seed,
        return_samples=True,
    )["samples"]
    if samples.shape != (size, 2):
        raise ValueError("Seeded REVEALS sample dimensions differ")
    for draw, sample in zip(reference, samples, strict=True):
        left = Fraction(int(draw[0])) / model_factors[0]
        right = Fraction(int(draw[1])) / model_factors[1]
        exact = 100 * left / (left + right)
        if any(
            not math.isfinite(float(actual))
            or abs(Fraction.from_float(float(actual)) - target)
            > Fraction(1, 2000) + Fraction(1, 10**10)
            for actual, target in zip(sample, (exact, 100 - exact), strict=True)
        ):
            raise ValueError("Seeded REVEALS sample differs from exact ratio")
    return {
        "sample_size": total,
        "outcomes": total + 1,
        "first_probability_binary64": float(probability[0]).hex(),
        "second_probability": "exact residual 1 - first probability",
        "probability_mass": "1",
        "betula_mean_percent": _enclose(mean),
        "betula_population_variance_percent_squared": _enclose(variance),
        "seeded_replay": {
            "seed": seed,
            "draws": size,
            "generator": type(np.random.default_rng(seed).bit_generator).__name__,
            "numpy_version": np.__version__,
        },
        "scope": "Conditional two-taxon pollen-grain multinomial working law at fixed parameters and selected point ages. Uses the actual binary64 first probability and exact residual; assumes the mathematical binomial law, not a proof of NumPy RNG distribution. Population variance is not a sample SD, site bootstrap, age uncertainty, independent vegetation validation, or full vegetation cover.",
    }
