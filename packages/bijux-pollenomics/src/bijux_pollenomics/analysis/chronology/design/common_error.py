"""Exact Gaussian common-error and conditional control-design certificates."""

from fractions import Fraction


def common_error(
    n: int, independent: Fraction, common: Fraction
) -> tuple[Fraction, Fraction]:
    """Return mean information and variance under a positive covariance.

    For observations of one scalar event time, covariance is
    independent*I + common*11ᵀ with independent > 0 and common >= 0.
    The result is conditional GLS information and variance, not a posterior.
    """
    if (
        type(n) is not int
        or n < 1
        or type(independent) is not Fraction
        or independent <= 0
        or type(common) is not Fraction
        or common < 0
    ):
        raise ValueError(
            "positive independent variance and nonnegative common variance required"
        )
    variance = independent / n + common
    return 1 / variance, variance


def independent_increment_variance(independent: Fraction) -> Fraction:
    """Variance of a difference of two controls with the same common error."""
    common_error(2, independent, Fraction())
    return 2 * independent


def reduction(
    prior: tuple[tuple[Fraction, Fraction], tuple[Fraction, Fraction]],
    target: tuple[Fraction, Fraction],
    candidate: tuple[Fraction, Fraction],
    error: Fraction,
) -> Fraction:
    """Exact posterior contrast-variance reduction in a two-state model.

    Prior covariance must be symmetric positive semidefinite, and the candidate
    must have independent positive observation noise. All inputs are exact.
    """
    try:
        a, b = prior
        k00, k01 = a
        k10, k11 = b
        u0, u1 = target
        v0, v1 = candidate
    except (ValueError, TypeError) as exc:
        raise ValueError("two-dimensional covariance and vectors required") from exc
    if (
        any(
            type(x) is not Fraction for x in (k00, k01, k10, k11, u0, u1, v0, v1, error)
        )
        or k00 < 0
        or k11 < 0
        or k01 != k10
        or k00 * k11 < k01 * k10
        or error <= 0
    ):
        raise ValueError(
            "positive-semidefinite covariance and positive independent noise required"
        )
    ka0, ka1 = k00 * v0 + k01 * v1, k10 * v0 + k11 * v1
    numerator = u0 * ka0 + u1 * ka1
    denominator = error + v0 * ka0 + v1 * ka1
    return numerator * numerator / denominator


def optimal_controls(
    prior: tuple[tuple[Fraction, Fraction], tuple[Fraction, Fraction]],
    target: tuple[Fraction, Fraction],
    candidates: tuple[tuple[Fraction, Fraction], ...],
    error: Fraction,
) -> tuple[Fraction, tuple[int, ...]]:
    """Exhaust a nonempty finite candidate design, retaining all tied optima."""
    if not candidates:
        raise ValueError("a nonempty candidate set is required")
    values = tuple(reduction(prior, target, a, error) for a in candidates)
    best = max(values)
    return best, tuple(i for i, value in enumerate(values) if value == best)


def conditional_reduction(
    target_variance: Fraction, control_variance: Fraction, covariance: Fraction
) -> Fraction:
    """Reduce contrast variance using covariance conditional on existing data.

    The supplied quantities are Var(U|D), Var(Y|D), and Cov(U,Y|D) from one
    jointly Gaussian model. Control noise may share errors with existing data
    or the state; callers must first calculate the corresponding conditional
    covariance. A non-positive control variance or impossible covariance is refused.
    """
    if (
        any(
            type(x) is not Fraction
            for x in (target_variance, control_variance, covariance)
        )
        or target_variance < 0
        or control_variance <= 0
        or covariance * covariance > target_variance * control_variance
    ):
        raise ValueError(
            "a valid conditional covariance with positive control variance is required"
        )
    return covariance * covariance / control_variance
