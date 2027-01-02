"""Exact finite-mixture controls for marker ratios and fixed-sample intervals."""

from fractions import Fraction as Q
from math import comb


def _validate(n: int, p: Q) -> None:
    if type(n) is not int or n < 1 or type(p) is not Q or not 0 < p <= 1:
        raise ValueError(
            "positive fixed count and rational marker probability in (0, 1] required"
        )


def mass(n: int, k: int, p: Q) -> Q:
    _validate(n, p)
    if type(k) is not int or not 0 <= k <= n:
        raise ValueError("marker count must be between zero and total")
    return comb(n, k) * p**k * (1 - p) ** (n - k)


def ratio_moments(n: int, p: Q) -> tuple[Q, Q, Q]:
    """Return zero probability, mean and variance conditional on K > 0."""
    _validate(n, p)
    zero = mass(n, 0, p)
    mean = sum((mass(n, k, p) * Q(n - k, k) for k in range(1, n + 1)), Q()) / (1 - zero)
    second = sum((mass(n, k, p) * Q(n - k, k) ** 2 for k in range(1, n + 1)), Q()) / (
        1 - zero
    )
    return zero, mean, second - mean**2


def shared_covariance(
    mean: Q,
    variance: Q,
    spike_mean: Q,
    spike_variance: Q,
    *,
    shared_counts: bool = False,
) -> Q:
    """Independent count ratios by default; shared counts give maximal dependence."""
    if (
        any(
            type(x) is not Q or x < 0
            for x in (mean, variance, spike_mean, spike_variance)
        )
        or spike_mean == 0
        or (mean == 0 and variance != 0)
        or type(shared_counts) is not bool
    ):
        raise ValueError(
            "valid nonnegative ratio moments and positive spike mean required"
        )
    common = spike_variance * mean**2
    if shared_counts:
        common += (spike_variance + spike_mean**2) * variance
    return common


def confidence_set(
    n: int, k: int, grid: tuple[Q, ...], alpha: Q, *, fixed_sample: bool = True
) -> tuple[Q, ...]:
    """Invert probability-ordered exact tests on a declared finite parameter grid."""
    if fixed_sample is not True:
        raise ValueError("fixed sample size required; optional stopping is not covered")
    if not isinstance(grid, tuple) or not grid or len(set(grid)) != len(grid):
        raise ValueError("nonempty unique probability grid required")
    if type(alpha) is not Q or not 0 < alpha < 1:
        raise ValueError("significance must be an exact fraction in (0, 1)")
    accepted = []
    for p in grid:
        observed = mass(n, k, p)
        value = sum(
            (mass(n, j, p) for j in range(n + 1) if mass(n, j, p) <= observed), Q()
        )
        if value >= alpha:
            accepted.append(p)
    return tuple(accepted)


def relative_threshold(n: int, grid: tuple[Q, ...], alpha: Q, width: Q) -> int | None:
    """Smallest fixed-n K threshold whose attainable intervals meet relative width."""
    if type(width) is not Q or width < 0:
        raise ValueError("nonnegative exact relative width required")
    confidence_set(n, 0, grid, alpha)
    for threshold in range(1, n + 1):
        good = True
        for k in range(threshold, n + 1):
            support = confidence_set(n, k, grid, alpha)
            if not support:
                good = False
                break
            ratios = [(1 - p) / p for p in support]
            lower, upper = min(ratios), max(ratios)
            if lower == 0 or (upper - lower) / lower > width:
                good = False
                break
        if good:
            return threshold
    return None


def concentration_bounds(
    pollen: int, marker: int, spike: tuple[Q, Q], volume: tuple[Q, Q], *, unit: str
) -> tuple[Q, Q]:
    """Conditional monotone bounds from positive compatible amount and volume."""
    if type(pollen) is not int or pollen < 0 or type(marker) is not int or marker <= 0:
        raise ValueError(
            "nonnegative pollen and positive observed marker support required"
        )
    if unit != "count/volume":
        raise ValueError("incompatible marker and sample units")
    if any(
        not isinstance(x, tuple)
        or len(x) != 2
        or any(type(v) is not Q for v in x)
        or not 0 < x[0] <= x[1]
        for x in (spike, volume)
    ):
        raise ValueError("positive ordered exact spike and volume bounds required")
    return Q(pollen, marker) * spike[0] / volume[1], Q(pollen, marker) * spike[
        1
    ] / volume[0]
