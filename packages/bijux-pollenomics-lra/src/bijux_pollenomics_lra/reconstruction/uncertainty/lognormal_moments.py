"""Qualify a source-labelled Gaussian transform of positive PPE moments."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal, localcontext
from fractions import Fraction
from typing import Any

import numpy as np

from bijux_pollenomics_lra.models.covariance import covariance_validation_error
from bijux_pollenomics_lra.models.errors import ValidationError


@dataclass(frozen=True)
class LognormalMoments:
    """The represented Gaussian moments and their verified covariance scope."""

    axis: tuple[str, ...]
    mean: np.ndarray[Any, Any]
    covariance: np.ndarray[Any, Any]
    minimum_log_argument: Fraction
    covariance_status: str


def _log_bounds(argument: Fraction) -> tuple[Fraction, Fraction]:
    """Enclose the log of an exact positive argument using monotone rounding."""
    if argument == 1:
        return Fraction(0), Fraction(0)
    with localcontext() as context:
        context.prec = 80
        context.Emin, context.Emax = -1024, 1024
        numerator, denominator = (
            Decimal(argument.numerator),
            Decimal(argument.denominator),
        )
        context.rounding = ROUND_FLOOR
        lower = (numerator / denominator).ln().next_minus()
        context.rounding = ROUND_CEILING
        upper = (numerator / denominator).ln().next_plus()
    return Fraction(lower), Fraction(upper)


def _certify_coupled_block(
    arguments: list[list[Fraction]], matrix: np.ndarray[Any, Any], active: list[int]
) -> None:
    """Use a rational perturbation bound and LDL pivots on the active block."""
    representatives: dict[tuple[Fraction, ...], int] = {}
    for i in active:
        duplicate = representatives.setdefault(
            tuple(arguments[i][j] for j in active), i
        )
        if not np.array_equal(matrix[i], matrix[duplicate]):
            raise ValidationError(
                "Identical Gaussian factors differ after representation"
            )
    # Identical exact rows represent the same Gaussian factor. Grouping them
    # preserves its null directions before testing the remaining active block.
    active = list(representatives.values())
    center = [
        [Fraction.from_float(float(matrix[i, j])) for j in active] for i in active
    ]
    error = Fraction(0)
    for row_index, i in enumerate(active):
        row_error = Fraction(0)
        for column, j in enumerate(active):
            lower, upper = _log_bounds(arguments[i][j])
            value = center[row_index][column]
            row_error += max(abs(value - lower), abs(upper - value))
        error = max(error, row_error)

    # Symmetry bounds the operator norm of the transform error by the maximum
    # row sum. Positive pivots after this shift certify the unrounded transform.
    for i, row in enumerate(center):
        row[i] -= error
    for i, row in enumerate(center):
        pivot = row[i]
        if pivot <= 0:
            raise ValidationError(
                "Gaussian covariance has no certified positive active block"
            )
        for j in range(i + 1, len(center)):
            factor = center[j][i] / pivot
            for k in range(i + 1, len(center)):
                center[j][k] -= factor * row[k]


def qualify_lognormal_moments(
    axis: tuple[str, ...],
    means: np.ndarray[Any, Any],
    covariance_axis: tuple[str, ...],
    covariance: np.ndarray[Any, Any],
) -> LognormalMoments:
    """Require a valid Gaussian transform before drawing on a shared PPE axis.

    Arithmetic starts from the exact represented binary64 PPE moments. An
    all-zero variance coordinate is deterministic. A coupled block which the
    finite enclosure cannot separate from a PSD boundary is refused.
    """
    size = len(axis)
    if (
        not 0 < size <= 32
        or any(type(name) is not str or not name for name in axis)
        or len(set(axis)) != size
        or axis != covariance_axis
    ):
        raise ValidationError("PPE mean and covariance taxon axes differ")
    if (
        not isinstance(means, np.ndarray)
        or not isinstance(covariance, np.ndarray)
        or np.ma.isMaskedArray(means)
        or np.ma.isMaskedArray(covariance)
        or means.dtype != np.dtype("float64")
        or covariance.dtype != np.dtype("float64")
        or means.shape != (size,)
        or covariance.shape != (size, size)
    ):
        raise ValidationError(
            "PPE moments require finite binary64 values on the labelled axes"
        )
    if not np.isfinite(means).all() or np.any(means <= 0):
        raise ValidationError("PPE means must be finite and positive")
    if not np.array_equal(covariance, covariance.T):
        raise ValidationError("PPE covariance must be exactly symmetric")
    if covariance_validation_error(covariance) is not None:
        raise ValidationError("PPE covariance is not supported positive semidefinite")

    exact_means = [Fraction.from_float(float(value)) for value in means]
    arguments = [
        [
            1 + Fraction.from_float(float(value)) / (exact_means[i] * exact_means[j])
            for j, value in enumerate(row)
        ]
        for i, row in enumerate(covariance)
    ]
    minimum = min(min(row) for row in arguments)
    if minimum <= 0:
        raise ValidationError("Gaussian transform requires positive log arguments")
    with np.errstate(over="ignore", under="ignore", divide="ignore", invalid="ignore"):
        scales = np.outer(means, means)
        ratios = covariance / scales
        gaussian_covariance = np.log1p(ratios)
        gaussian_mean = np.log(means) - np.diag(gaussian_covariance) / 2
    if (
        not np.isfinite(scales).all()
        or np.any(scales <= 0)
        or np.any((covariance != 0) & (gaussian_covariance == 0))
        or not np.isfinite(gaussian_covariance).all()
        or not np.isfinite(gaussian_mean).all()
    ):
        raise ValidationError(
            "Gaussian transform is not representable without lost support"
        )
    if not np.array_equal(gaussian_covariance, gaussian_covariance.T):
        raise ValidationError(
            "Represented Gaussian covariance must be exactly symmetric"
        )

    if np.any(covariance != np.diag(np.diag(covariance))):
        _certify_coupled_block(
            arguments,
            gaussian_covariance,
            np.flatnonzero(np.diag(covariance) > 0).tolist(),
        )
        status = "coupled_active_block_certified"
    else:
        status = "exact_nonnegative_diagonal"
    gaussian_mean.setflags(write=False)
    gaussian_covariance.setflags(write=False)
    return LognormalMoments(axis, gaussian_mean, gaussian_covariance, minimum, status)
