"""Moments of a finite, synthetic positive-increment chronology.

The initial age is independent of the jointly Gaussian log increments. The
results are numerical evaluations of exact moment identities, not interval
certificates or a fit to sediment observations.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from math import exp, expm1, isfinite


def _positive_semidefinite(matrix: tuple[tuple[Fraction, ...], ...]) -> bool:
    """Check a rational symmetric matrix by exact Schur complements."""
    remaining = [list(row) for row in matrix]
    while remaining:
        pivot = remaining[0][0]
        if pivot < 0:
            return False
        if pivot == 0:
            if any(value != 0 for value in remaining[0]):
                return False
            remaining = [row[1:] for row in remaining[1:]]
            continue
        remaining = [
            [
                remaining[i][j] - remaining[i][0] * remaining[0][j] / pivot
                for j in range(1, len(remaining))
            ]
            for i in range(1, len(remaining))
        ]
    return True


@dataclass(frozen=True, slots=True)
class ChronologyMoments:
    """Increment and cumulative-age moments in the supplied time units."""

    increment_mean: tuple[float, ...]
    increment_covariance: tuple[tuple[float, ...], ...]
    age_mean: tuple[float, ...]
    age_covariance: tuple[tuple[float, ...], ...]


def positive_increment_moments(
    log_mean: tuple[Fraction, ...],
    log_covariance: tuple[tuple[Fraction, ...], ...],
    *,
    initial_age: Fraction = Fraction(0),
    initial_variance: Fraction = Fraction(0),
) -> ChronologyMoments:
    """Compute finite moments for deeper-is-older cumulative ages.

    Covariance parameters are exact rationals so an invalid covariance is
    refused without a numerical positive-semidefinite tolerance. Initial age
    is fixed when its variance is zero; otherwise it is independent of every
    increment and its distribution need only have the stated finite moments.
    """
    n = len(log_mean)
    if (
        not n
        or any(type(value) is not Fraction for value in log_mean)
        or len(log_covariance) != n
        or any(len(row) != n for row in log_covariance)
        or any(type(value) is not Fraction for row in log_covariance for value in row)
        or type(initial_age) is not Fraction
        or type(initial_variance) is not Fraction
        or initial_variance < 0
    ):
        raise ValueError("A nonempty rational mean and covariance are required")
    if any(
        log_covariance[i][j] != log_covariance[j][i] for i in range(n) for j in range(n)
    ):
        raise ValueError("Log-increment covariance must be symmetric")
    if not _positive_semidefinite(log_covariance):
        raise ValueError("Log-increment covariance must be positive semidefinite")
    try:
        means = tuple(
            exp(float(log_mean[i] + log_covariance[i][i] / 2)) for i in range(n)
        )
        increment_covariance = tuple(
            tuple(
                means[i] * means[j] * expm1(float(log_covariance[i][j]))
                for j in range(n)
            )
            for i in range(n)
        )
        ages = tuple(float(initial_age) + sum(means[:i]) for i in range(n + 1))
        cumulative = [[float(initial_variance)] * (n + 1)]
        for row in increment_covariance:
            row_sum = 0.0
            age_row = [float(initial_variance)]
            for j, value in enumerate(row, start=1):
                row_sum += value
                age_row.append(cumulative[-1][j] + row_sum)
            cumulative.append(age_row)
        age_covariance = tuple(tuple(row) for row in cumulative)
    except OverflowError as exc:
        raise ValueError(
            "Moment calculation exceeds finite floating-point range"
        ) from exc
    if (
        any(value <= 0 for value in means)
        or any(
            log_covariance[i][i] > 0 and increment_covariance[i][i] <= 0
            for i in range(n)
        )
        or not all(
            isfinite(value)
            for value in (
                *means,
                *ages,
                *(v for row in increment_covariance for v in row),
                *(v for row in age_covariance for v in row),
            )
        )
    ):
        raise ValueError("Moment calculation exceeds finite floating-point range")
    return ChronologyMoments(means, increment_covariance, ages, age_covariance)
