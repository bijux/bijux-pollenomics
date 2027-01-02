"""Conditional calibration covariance and finite prior-sensitivity controls.

The parameters describe a supplied model.  They do not qualify a calibration
curve, dated control, prior or posterior for any historical sediment core.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
import math

import numpy as np


@dataclass(frozen=True, slots=True)
class GaussianControls:
    """Conditional observation covariance and log likelihood at supplied ages."""

    covariance: tuple[tuple[float, ...], ...]
    log_likelihood: float


def exponential_calibration_covariance(
    ages: Sequence[float], *, variance: float, length_scale: float
) -> tuple[tuple[float, ...], ...]:
    """Evaluate a declared synthetic Gaussian process kernel at candidate ages.

    The exponential kernel is positive semidefinite on the real line for
    nonnegative variance and positive length scale.  Parameters and age units
    must be supplied consistently; no historical calibration is implied.
    """
    points = np.asarray(ages, dtype=float)
    if (
        points.ndim != 1
        or not points.size
        or not np.all(np.isfinite(points))
        or not math.isfinite(variance)
        or variance < 0
        or not math.isfinite(length_scale)
        or length_scale <= 0
    ):
        raise ValueError("finite ages and valid kernel parameters are required")
    matrix = variance * np.exp(
        -np.abs(points[:, None] - points[None, :]) / length_scale
    )
    return tuple(tuple(float(value) for value in row) for row in matrix)


def gaussian_controls(
    observations: Sequence[float],
    calibration_mean: Sequence[float],
    calibration_covariance: Sequence[Sequence[float]],
    measurement_variances: Sequence[float],
) -> GaussianControls:
    """Integrate a finite Gaussian calibration vector at fixed candidate ages.

    The caller evaluates both mean and covariance at the same candidate ages.
    Measurement errors are independent of one another and of calibration.
    Floating-point linear algebra is not an outward enclosure of the result.
    """
    observed = np.asarray(observations, dtype=float)
    mean = np.asarray(calibration_mean, dtype=float)
    variances = np.asarray(measurement_variances, dtype=float)
    covariance = np.asarray(calibration_covariance, dtype=float)
    if (
        observed.ndim != 1
        or observed.size == 0
        or mean.shape != observed.shape
        or variances.shape != observed.shape
        or covariance.shape != (observed.size, observed.size)
        or not all(
            np.all(np.isfinite(x)) for x in (observed, mean, variances, covariance)
        )
        or np.any(variances <= 0)
        or not np.array_equal(covariance, covariance.T)
    ):
        raise ValueError("Gaussian controls require finite aligned symmetric inputs")
    if np.linalg.eigvalsh(covariance).min() < 0:
        raise ValueError("calibration covariance must be positive semidefinite")
    joint = covariance + np.diag(variances)
    try:
        factor = np.linalg.cholesky(joint)
    except np.linalg.LinAlgError as error:
        raise ValueError(
            "joint control covariance must be positive definite"
        ) from error
    residual = observed - mean
    standardized = np.linalg.solve(factor, residual)
    log_det = 2 * np.log(np.diag(factor)).sum()
    value = -0.5 * (
        observed.size * math.log(2 * math.pi) + log_det + standardized @ standardized
    )
    if not np.all(np.isfinite(joint)) or not math.isfinite(value):
        raise ValueError("Gaussian computation produced a nonfinite result")
    return GaussianControls(
        tuple(tuple(float(x) for x in row) for row in joint), float(value)
    )


def cross_core_difference_variance(
    response_a: Fraction,
    response_b: Fraction,
    shared_variance: Fraction | None,
    residual_variance_a: Fraction,
    residual_variance_b: Fraction,
) -> Fraction | None:
    """Variance of A−B given independent residuals and a shared scalar error.

    A missing shared variance gives an unavailable result. Conditional
    independence is a model premise, not established by separate laboratories.
    """
    values = (response_a, response_b, residual_variance_a, residual_variance_b)
    if any(type(value) is not Fraction for value in values):
        raise ValueError("exact rational model parameters are required")
    if residual_variance_a < 0 or residual_variance_b < 0:
        raise ValueError("residual variances must be nonnegative")
    if shared_variance is None:
        return None
    if type(shared_variance) is not Fraction or shared_variance < 0:
        raise ValueError("shared variance must be a nonnegative rational")
    return (
        residual_variance_a
        + residual_variance_b
        + (response_a - response_b) ** 2 * shared_variance
    )


@dataclass(frozen=True, slots=True)
class PriorComparison:
    """Exact discrete posterior distance and conservative sensitivity bound."""

    posterior_a: tuple[Fraction, ...]
    posterior_b: tuple[Fraction, ...]
    prior_total_variation: Fraction
    posterior_total_variation: Fraction
    upper_bound: Fraction | None


def compare_priors(
    prior_a: Sequence[Fraction],
    prior_b: Sequence[Fraction],
    likelihood: Sequence[Fraction],
) -> PriorComparison:
    """Compare finite priors under one fixed, nonnegative likelihood.

    The posterior bound is unavailable if likelihood has no positive lower
    bound on the represented finite state space.  Both posteriors must exist.
    """
    a, b, like = tuple(prior_a), tuple(prior_b), tuple(likelihood)
    if (
        not a
        or len(a) != len(b)
        or len(a) != len(like)
        or any(type(x) is not Fraction for x in (*a, *b, *like))
        or any(x < 0 for x in (*a, *b, *like))
        or sum(a, Fraction()) != 1
        or sum(b, Fraction()) != 1
    ):
        raise ValueError("aligned normalized exact priors and likelihood are required")
    za = sum((x * y for x, y in zip(a, like, strict=True)), Fraction())
    zb = sum((x * y for x, y in zip(b, like, strict=True)), Fraction())
    if za <= 0 or zb <= 0:
        raise ValueError("each posterior requires positive evidence")
    pa = tuple(x * y / za for x, y in zip(a, like, strict=True))
    pb = tuple(x * y / zb for x, y in zip(b, like, strict=True))
    prior_tv = sum((abs(x - y) for x, y in zip(a, b, strict=True)), Fraction()) / 2
    posterior_tv = (
        sum((abs(x - y) for x, y in zip(pa, pb, strict=True)), Fraction()) / 2
    )
    lower, upper = min(like), max(like)
    bound = min(Fraction(1), 2 * upper * prior_tv / lower) if lower > 0 else None
    return PriorComparison(pa, pb, prior_tv, posterior_tv, bound)


def slow_rate_posterior_bounds(
    lower: Fraction,
    upper: Fraction,
    likelihood_slow: Fraction,
    likelihood_fast: Fraction,
    *,
    event_under_slow: bool,
    event_under_fast: bool,
) -> tuple[Fraction, Fraction]:
    """Sharp event-probability bounds for a two-rate finite prior family.

    ``lower`` and ``upper`` bound the prior weight of a declared slow-rate
    state.  The finite likelihoods must be positive and fixed across the
    family. This is not an empirical accumulation-rate posterior.
    """
    if (
        any(
            type(x) is not Fraction
            for x in (lower, upper, likelihood_slow, likelihood_fast)
        )
        or not 0 <= lower <= upper <= 1
        or likelihood_slow <= 0
        or likelihood_fast <= 0
        or type(event_under_slow) is not bool
        or type(event_under_fast) is not bool
    ):
        raise ValueError("finite rate prior family or likelihood differs")

    def posterior(t: Fraction) -> Fraction:
        weight = t * likelihood_slow
        return (
            weight * int(event_under_slow)
            + (1 - t) * likelihood_fast * int(event_under_fast)
        ) / (weight + (1 - t) * likelihood_fast)

    ends = (posterior(lower), posterior(upper))
    return min(ends), max(ends)


def rate_duration_event_bounds(
    slow_rate: Fraction,
    fast_rate: Fraction,
    depth: Fraction,
    duration_threshold: Fraction,
    *,
    lower_prior: Fraction,
    upper_prior: Fraction,
    slow_likelihood: Fraction,
    fast_likelihood: Fraction,
) -> tuple[Fraction, Fraction]:
    """Bound a finite-model duration event across slow-rate prior weights.

    Rates are positive depth units per time unit.  The event is whether the
    duration for a fixed positive depth is at least the declared threshold.
    """
    if (
        any(
            type(value) is not Fraction
            for value in (slow_rate, fast_rate, depth, duration_threshold)
        )
        or not 0 < slow_rate < fast_rate
        or depth <= 0
        or duration_threshold < 0
    ):
        raise ValueError("positive distinct rates and depth are required")
    return slow_rate_posterior_bounds(
        lower_prior,
        upper_prior,
        slow_likelihood,
        fast_likelihood,
        event_under_slow=depth / slow_rate >= duration_threshold,
        event_under_fast=depth / fast_rate >= duration_threshold,
    )
