"""Reconstruction draws for the LRA engine."""

from __future__ import annotations

from fractions import Fraction

import numpy as np

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.validation import (
    _reject_complex_values,
    _reject_masked_values,
    integer,
    rng_from,
    vector,
)
from bijux_pollenomics_lra.reconstruction.regional_inputs import _pollen_float_array


def rnorm_reveals(
    n: int,
    mean: object | None = None,
    sds: object | None = None,
    *,
    rng: None | int | np.random.Generator = None,
    max_attempts: int = 100_000,
) -> np.ndarray:
    """Draw a whole normal vector repeatedly until every PPE is nonnegative.

    This reproduces the source's *whole-vector* rejection rule.  A finite
    attempt cap prevents an accidental infinite loop for pathological inputs.
    """
    n = integer(n, "n")
    generator = rng_from(rng)
    _reject_masked_values(mean, "mean")
    _reject_masked_values(sds, "sds")
    captured = []
    for value, name in ((mean, "mean"), (sds, "sds")):
        if value is None:
            raw = np.ones(n)
        else:
            _reject_complex_values(value, name)
            raw = np.asarray(value).copy()
            _reject_complex_values(raw, name)
        captured.append(raw)
    means = np.broadcast_to(np.asarray(captured[0], dtype=float), (n,))
    errors = np.broadcast_to(np.asarray(captured[1], dtype=float), (n,))
    if not np.isfinite(means).all() or not np.isfinite(errors).all():
        raise ValidationError("PPE normal parameters must be finite")
    if np.any(errors < 0):
        raise ValidationError("PPE standard deviations cannot be negative")
    # NumPy rejects negative zero as a scale although it denotes zero uncertainty.
    errors = np.where(errors == 0, 0.0, errors)
    if np.any((means < 0) & (errors == 0)):
        raise ValidationError(
            "Positive PPE sampling is impossible for a negative mean and zero SD"
        )
    for _ in range(integer(max_attempts, "max_attempts")):
        with np.errstate(over="ignore", invalid="ignore"):
            draw = generator.normal(means, errors)
        if not np.isfinite(draw).all():
            raise ValidationError("PPE normal proposal is nonfinite")
        if np.all(draw >= 0):
            return draw
    raise ValidationError("Positive-PPE rejection sampler exceeded max_attempts")


def _multinomial_pollen_total(values: np.ndarray) -> int:
    """Validate the trial count without rounding an integral source sum.

    Fractional source counts retain the historical near-integer total rule.
    With multiple positive taxa, totals above 2**53 are refused because a
    possible integer outcome cannot be represented by downstream float counts.
    """
    with np.errstate(over="ignore"):
        total = float(values.sum())
    if not np.isfinite(total):
        raise ValidationError("A multinomial pollen total must be finite")
    exact_total = sum(
        (Fraction.from_float(float(value)) for value in values), Fraction()
    )
    trials = round(exact_total)
    if exact_total <= 0 or abs(exact_total - trials) > Fraction.from_float(1e-8):
        raise ValidationError("A multinomial pollen total must be a positive integer")
    if trials <= 0:
        raise ValidationError("A multinomial pollen total must be a positive integer")
    if trials > np.iinfo(np.int64).max:
        raise ValidationError("A multinomial pollen total exceeds the supported range")
    if trials > 2**53 and (
        np.count_nonzero(values) > 1 or int(float(trials)) != trials
    ):
        raise ValidationError(
            "A multinomial pollen total cannot preserve exact float counts"
        )
    return trials


def _multinomial_denominator(values: np.ndarray, trials: int) -> float | int:
    """Keep ordinary source arithmetic unless its rounded total loses a trial."""
    total = float(values.sum())
    return total if round(total) == trials else trials


def _percentage_multinomial_denominator(values: np.ndarray, trials: int) -> float | int:
    """Refuse percentages above 100 from the historical count denominator."""
    denominator = _multinomial_denominator(values, trials)
    if denominator < trials:
        raise ValidationError(
            "Pollen percentage denominator is smaller than sampled trial count"
        )
    return denominator


def _pollen_probabilities(values: np.ndarray, total: float | int) -> np.ndarray:
    """Do not convert a positive taxon into an impossible outcome."""
    with np.errstate(under="ignore"):
        probabilities = values / total
    if np.any((values > 0) & (probabilities == 0)):
        raise ValidationError("Positive pollen support is lost during normalization")
    return probabilities


def _multinomial_probabilities(values: np.ndarray, total: int) -> np.ndarray:
    """Refuse a collapsed conditional probability before a later positive taxon."""
    probabilities = _pollen_probabilities(
        values, _multinomial_denominator(values, total)
    )
    last_positive = int(np.flatnonzero(values > 0)[-1])
    remaining = 1.0
    for index, probability in enumerate(probabilities[:-1]):
        # NumPy samples each category conditional on the remaining mass and
        # assigns the final category the residual, ignoring its supplied p.
        if index < last_positive and (
            remaining <= 0 or float(probability) / remaining >= 1.0
        ):
            raise ValidationError(
                "Positive pollen support is lost in multinomial sampling"
            )
        remaining -= float(probability)
    if values[-1] == 0 and remaining != 0:
        raise ValidationError(
            "Zero pollen support is not preserved by the multinomial residual"
        )
    return probabilities


def multidraw(
    counts: object,
    *,
    rng: None | int | np.random.Generator = None,
) -> np.ndarray:
    """Return a multinomial count draw.

    Fractional inputs retain the near-integer rule: the exact sum of their
    binary64 values must be within 1e-8 of a positive integer, which is sampled.
    Their sum is not claimed to be an exact integer observation. A trailing
    zero taxon is refused when binary64 residual sampling could give it mass.
    Admitted inputs retain the existing NumPy seeded sequence.
    """
    values = vector(_pollen_float_array(counts), "counts", nonnegative=True)
    total = _multinomial_pollen_total(values)
    probabilities = _multinomial_probabilities(values, total)
    return rng_from(rng).multinomial(total, probabilities)


def rmultinom_reveals(
    n: int = 1,
    pollen: object | None = None,
    *,
    rng: None | int | np.random.Generator = None,
) -> np.ndarray:
    """Draw pollen percentages in the source taxa-by-replicates orientation.

    The historical near-integer rule remains available when its original count
    denominator is at least the sampled trial count. A smaller denominator is
    refused before sampling because it can produce a percentage above 100.
    Admitted ordinary inputs retain their seeded draws and source arithmetic;
    a binary64 percentage overshoot is recomputed by dividing before scaling.
    """
    n = integer(n, "n")
    values = vector(_pollen_float_array(pollen), "pollen", nonnegative=True)
    total = _multinomial_pollen_total(values)
    probabilities = _multinomial_probabilities(values, total)
    denominator = _percentage_multinomial_denominator(values, total)
    draws = rng_from(rng).multinomial(total, probabilities, size=n)
    if total > np.iinfo(np.int64).max // 100:
        return 100.0 * (draws.T / denominator)
    percentages = 100 * draws.T / denominator
    if np.any(percentages > 100):
        # Integer scaling can round above 100 when converted to binary64.
        # Reorder only affected cells so ordinary seeded outputs retain their
        # source-compatible arithmetic.
        overshoot = percentages > 100
        percentages[overshoot] = 100.0 * (draws.T[overshoot] / denominator)
        if np.any(percentages > 100):
            raise ValidationError("Pollen percentages exceed the supported range")
    return percentages


def maher_counts(
    n: int = 1,
    pollen: object | None = None,
    *,
    rng: None | int | np.random.Generator = None,
) -> np.ndarray:
    """Apply Maher's equation with a bounded negative-tail cancellation fix.

    Tiny totals are refused before sampling. Other unresolved arithmetic is
    refused after consuming the normal draw.
    """
    del n  # retained for callback compatibility
    values = vector(_pollen_float_array(pollen), "pollen", nonnegative=True)
    with np.errstate(over="ignore"):
        total = float(values.sum())
    if not np.isfinite(total):
        raise ValidationError("Pollen total must be finite")
    if total <= 0:
        raise ValidationError("Pollen total must be positive")
    if total < np.sqrt(np.finfo(float).tiny):
        raise ValidationError("Pollen total is too small for Maher sampling")
    proportions = _pollen_probabilities(values, total)
    normal = rng_from(rng).normal(size=len(values))
    with np.errstate(over="ignore", invalid="ignore", divide="ignore", under="ignore"):
        if total > np.sqrt(np.finfo(float).max / 4):
            inverse_total = 1 / total
            correction = normal**2 * inverse_total
            # Apply the percent scale before multiplying tiny square-root factors;
            # hypot avoids squaring representable terms into underflow.
            root_percent = np.hypot(
                (10 * np.sqrt(proportions))
                * (10 * np.sqrt(1 - proportions))
                * np.sqrt(inverse_total),
                50 * np.abs(normal) * inverse_total,
            )
            positive_percent = 100 * proportions
            direct = (positive_percent + 50 * correction + normal * root_percent) / (
                1 + correction
            )
            # Rationalize the negative-normal branch before subtracting nearly
            # equal terms; its numerator simplifies to the squared proportion.
            denominator = (
                positive_percent + 50 * correction + np.abs(normal) * root_percent
            )
            stable_negative = (
                np.divide(
                    positive_percent,
                    denominator,
                    out=np.zeros_like(proportions),
                    where=denominator > 0,
                )
                * positive_percent
            )
            result = np.asarray(
                np.where(normal < 0, stable_negative, direct), dtype=float
            )
            if not np.isfinite(result).all():
                raise ValidationError("Maher draw is numerically unresolved")
            return result
        offset = proportions + normal**2 / (2 * total)
        root = np.sqrt(
            proportions * (1 - proportions) / total + normal**2 / (4 * total**2)
        )
        if not np.isfinite(offset).all() or not np.isfinite(root).all():
            raise ValidationError("Maher draw is numerically unresolved")
        numerator = offset + normal * root
        if not np.isfinite(numerator).all():
            raise ValidationError("Maher draw is numerically unresolved")
        result = np.asarray(100 * numerator / (1 + normal**2 / total), dtype=float)
        # Rationalization avoids subtracting nearly equal nonnegative terms.
        # Multiplication after division retains small representable results.
        unresolved = (normal < 0) & (numerator <= offset * 1e-8)
        if np.any(unresolved):
            denominator = (
                offset[unresolved] + np.abs(normal[unresolved]) * root[unresolved]
            )
            p = proportions[unresolved]
            result[unresolved] = (
                np.divide(
                    100 * p, denominator, out=np.zeros_like(p), where=denominator > 0
                )
                * p
            )
        if not np.isfinite(result).all():
            raise ValidationError("Maher draw is numerically unresolved")
        return result


def rMaher(
    n: int = 1,
    pollen: object | None = None,
    *,
    rng: None | int | np.random.Generator = None,
) -> np.ndarray:
    """Follow the upstream helper's convention of discarding the first entry.

    The R helper expects a metadata-prefixed vector even though REVEALS passes a
    counts-only vector. This mismatch is retained and documented. Severe
    negative-tail cancellation is handled separately from the literal upstream
    floating-point expression. Use ``maher_counts`` for counts-only input.
    """
    values = vector(pollen, "pollen")
    if len(values) < 2:
        raise ValidationError("rMaher expects metadata followed by pollen counts")
    return maher_counts(n=n, pollen=values[1:], rng=rng)
