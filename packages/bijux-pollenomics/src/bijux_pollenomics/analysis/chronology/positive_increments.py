"""Moments of a finite, synthetic positive-increment chronology.

Results are numerical evaluations of moment identities, not interval
certificates or a fit to sediment observations.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, DecimalException, localcontext
from fractions import Fraction
from math import isclose, isfinite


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


def _decimal(value: Fraction) -> Decimal:
    return Decimal(value.numerator) / Decimal(value.denominator)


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
    initial_log_covariance: tuple[Fraction, ...] | None = None,
) -> ChronologyMoments:
    """Calculate moments for deeper-is-older cumulative ages.

    A random initial age and log increments are jointly Gaussian when their
    cross covariance is supplied. A fixed age has zero variance and zero cross
    covariance. Exact rational covariance parameters are checked for positive
    semidefiniteness; results are numerical, not interval enclosures.
    """
    n = len(log_mean)
    cross = (
        initial_log_covariance
        if initial_log_covariance is not None
        else (Fraction(0),) * n
    )
    if (
        not n
        or any(type(value) is not Fraction for value in log_mean)
        or len(log_covariance) != n
        or any(len(row) != n for row in log_covariance)
        or any(type(value) is not Fraction for row in log_covariance for value in row)
        or type(initial_age) is not Fraction
        or type(initial_variance) is not Fraction
        or initial_variance < 0
        or len(cross) != n
        or any(type(value) is not Fraction for value in cross)
    ):
        raise ValueError("A nonempty rational mean and covariance are required")
    if any(
        log_covariance[i][j] != log_covariance[j][i] for i in range(n) for j in range(n)
    ):
        raise ValueError("Log-increment covariance must be symmetric")
    joint = ((initial_variance, *cross),) + tuple(
        (cross[i], *log_covariance[i]) for i in range(n)
    )
    if not _positive_semidefinite(joint):
        raise ValueError("Joint covariance must be positive semidefinite")
    parameters = (
        *log_mean,
        *(v for row in log_covariance for v in row),
        initial_age,
        initial_variance,
        *cross,
    )
    precision = max(
        100,
        3
        * max(
            max(len(str(abs(v.numerator))), len(str(v.denominator))) for v in parameters
        )
        + 40,
    )
    if precision > 1000:
        raise ValueError("Moment calculation exceeds finite numerical range")
    previous: tuple[float, ...] | None = None
    try:
        for digits in (precision, precision + 50):
            with localcontext() as context:
                context.prec = digits
                means = tuple(
                    (_decimal(log_mean[i]) + _decimal(log_covariance[i][i]) / 2).exp()
                    for i in range(n)
                )
                inc_cov = tuple(
                    tuple(
                        means[i] * means[j] * (_decimal(log_covariance[i][j]).exp() - 1)
                        for j in range(n)
                    )
                    for i in range(n)
                )
                initial_cross = tuple(_decimal(cross[i]) * means[i] for i in range(n))
                ages = tuple(
                    _decimal(initial_age) + sum(means[:i], Decimal(0))
                    for i in range(n + 1)
                )
                prefix = [[Decimal(0)] * (n + 1)]
                for row in inc_cov:
                    row_sum = Decimal(0)
                    partial = [Decimal(0)]
                    for j, value in enumerate(row, start=1):
                        row_sum += value
                        partial.append(prefix[-1][j] + row_sum)
                    prefix.append(partial)
                age_cov = tuple(
                    tuple(
                        _decimal(initial_variance)
                        + sum(initial_cross[:i], Decimal(0))
                        + sum(initial_cross[:j], Decimal(0))
                        + prefix[i][j]
                        for j in range(n + 1)
                    )
                    for i in range(n + 1)
                )
                converted_means = tuple(float(v) for v in means)
                converted_ages = tuple(float(v) for v in ages)
                converted_inc = tuple(tuple(float(v) for v in row) for row in inc_cov)
                converted_age_cov = tuple(
                    tuple(float(v) for v in row) for row in age_cov
                )
                current = (
                    *converted_means,
                    *converted_ages,
                    *(v for row in converted_inc for v in row),
                    *(v for row in converted_age_cov for v in row),
                )
                if previous is not None and any(
                    not isclose(a, b, rel_tol=1e-13, abs_tol=0.0)
                    for a, b in zip(previous, current, strict=True)
                ):
                    raise ValueError(
                        "Moment calculation exceeds finite numerical range"
                    )
                previous = current
    except (DecimalException, OverflowError) as exc:
        raise ValueError("Moment calculation exceeds finite numerical range") from exc
    values = (
        *converted_means,
        *converted_ages,
        *(v for row in converted_inc for v in row),
        *(v for row in converted_age_cov for v in row),
    )
    if (
        not all(isfinite(value) for value in values)
        or any(value <= 0 for value in converted_means)
        or any(converted_ages[i] >= converted_ages[i + 1] for i in range(n))
        or any(
            (initial_variance > 0 or any(log_covariance[k][k] > 0 for k in range(i)))
            and converted_age_cov[i][i] <= 0
            for i in range(n + 1)
        )
        or any(
            log_covariance[i][j] != 0 and converted_inc[i][j] == 0
            for i in range(n)
            for j in range(n)
        )
    ):
        raise ValueError("Moment calculation exceeds finite numerical range")
    return ChronologyMoments(
        converted_means, converted_inc, converted_ages, converted_age_cov
    )
