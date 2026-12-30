"""Exact conditional moment screens and a constructive two-component law."""

from fractions import Fraction

Moments = tuple[tuple[Fraction, ...], ...]


def bounded_variance(mean: Fraction, upper: Fraction = Fraction(1)) -> Fraction:
    """E[X²] ≤ upper E[X] by the bounded support, then subtract mean²."""
    if not 0 <= mean <= upper or upper <= 0:
        raise ValueError("Mean must lie on a bounded nonnegative scale")
    return mean * (upper - mean)


def nonnegative_second_moments(
    means: tuple[Fraction, ...], covariance: Moments
) -> Moments:
    """Refuse impossible raw moments and closure on a unit simplex.

    For a random closed composition X, E[X_i X_j] is nonnegative,
    the raw second moment matrix is symmetric, and multiplying the
    pointwise closure identity by X_i gives row sum E[X_i]. These
    necessary conditions screen separately from positive semidefiniteness.
    """
    size = len(means)
    if (
        not size
        or any(type(m) is not Fraction or m < 0 for m in means)
        or sum(means) != 1
        or len(covariance) != size
        or any(
            len(row) != size or any(type(v) is not Fraction for v in row)
            for row in covariance
        )
    ):
        raise ValueError("Expected exact closed means and a matching covariance axis")
    seconds = tuple(
        tuple(value + means[i] * means[j] for j, value in enumerate(row))
        for i, row in enumerate(covariance)
    )
    for i, row in enumerate(seconds):
        if not 0 <= covariance[i][i] <= bounded_variance(means[i]):
            raise ValueError("Marginal variance exceeds bounded support")
        if any(v < 0 or v != seconds[j][i] for j, v in enumerate(row)):
            raise ValueError("Raw second moments must be symmetric and nonnegative")
        if sum(row) != means[i]:
            raise ValueError(
                "Raw second-moment rows must close to the corresponding mean"
            )
    return seconds


def two_component_law(
    mean: Fraction, variance: Fraction
) -> tuple[tuple[Fraction, tuple[Fraction, Fraction]], ...]:
    """Attain a feasible mean and variance with at most three exact atoms.

    The degenerate composition and the endpoint mixture share the same
    mean. Mixing them in proportion to the requested variance attains
    every variance between zero and the upper support bound.
    """
    if type(mean) is not Fraction or type(variance) is not Fraction:
        raise ValueError("Expected an exact mean and variance")
    cap = bounded_variance(mean)
    if not 0 <= variance <= cap:
        raise ValueError("Variance cannot be attained on the unit interval")
    if not variance:
        return ((Fraction(1), (mean, 1 - mean)),)
    weight = variance / cap
    return tuple(
        (mass, value)
        for mass, value in (
            (weight * (1 - mean), (Fraction(0), Fraction(1))),
            (1 - weight, (mean, 1 - mean)),
            (weight * mean, (Fraction(1), Fraction(0))),
        )
        if mass
    )
