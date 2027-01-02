"""Exact variance for a stated correlated two-source model."""

from fractions import Fraction

Q = Fraction


def worst_two_source_variance(
    weight: Q, sigma1: Q, sigma2: Q, lower_rho: Q, upper_rho: Q
) -> Q:
    """Worst variance over a closed correlation interval and nonnegative weights."""
    if (
        any(type(x) is not Q for x in (weight, sigma1, sigma2, lower_rho, upper_rho))
        or not 0 <= weight <= 1
        or sigma1 < 0
        or sigma2 < 0
        or not -1 <= lower_rho <= upper_rho <= 1
    ):
        raise ValueError(
            "exact nonnegative scales, unit weight and correlation interval required"
        )
    other = 1 - weight
    return (
        weight**2 * sigma1**2
        + other**2 * sigma2**2
        + 2 * weight * other * upper_rho * sigma1 * sigma2
    )


def minimax_weight(sigma1: Q, sigma2: Q, upper_rho: Q) -> tuple[Q, Q]:
    """Return one constrained minimax weight and its exact variance."""
    if any(type(x) is not Q for x in (sigma1, sigma2, upper_rho)):
        raise ValueError("exact parameters are required")
    if sigma1 < 0 or sigma2 < 0 or not -1 <= upper_rho <= 1:
        raise ValueError("nonnegative scales and admissible correlation required")
    curvature = sigma1**2 + sigma2**2 - 2 * upper_rho * sigma1 * sigma2
    if curvature == 0:
        # All admissible weights tie; return an endpoint, not a uniqueness claim.
        weight = Q(1)
    else:
        weight = max(
            Q(0), min(Q(1), (sigma2**2 - upper_rho * sigma1 * sigma2) / curvature)
        )
    return weight, worst_two_source_variance(
        weight, sigma1, sigma2, upper_rho, upper_rho
    )


def three_source_worst(weights: tuple[Q, Q, Q]) -> Q:
    """Worst of diagonal and fully shared covariance over their convex hull."""
    if (
        not isinstance(weights, tuple)
        or len(weights) != 3
        or any(type(w) is not Q or w < 0 for w in weights)
        or sum(weights, Q()) != 1
    ):
        raise ValueError("three exact nonnegative weights summing to one required")
    weighted = tuple(w * s for w, s in zip(weights, (1, 2, 3), strict=True))
    diagonal = sum((x**2 for x in weighted), Q())
    shared = sum(weighted, Q()) ** 2
    return max(diagonal, shared)


def depth_difference_variance(shared_variance: Q, independent_variance: Q) -> Q:
    """Variance of a difference with one common and two independent errors."""
    if (
        type(shared_variance) is not Q
        or type(independent_variance) is not Q
        or shared_variance < 0
        or independent_variance < 0
    ):
        raise ValueError("nonnegative exact component variances required")
    # The common additive error cancels from the named difference.
    return 2 * independent_variance
