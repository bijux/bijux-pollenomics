"""Exact moment controls for synthetic marked and clustered counts."""

from fractions import Fraction


def compound_moments(
    event_mean: Fraction, marks: tuple[tuple[int, Fraction], ...]
) -> tuple[Fraction, Fraction, tuple[tuple[int, Fraction], ...]]:
    """Return mean, variance and identifiable positive-mark intensities."""
    if (
        not isinstance(event_mean, Fraction)
        or event_mean < 0
        or not marks
        or any(
            type(k) is not int or k < 0 or not isinstance(p, Fraction) or p < 0
            for k, p in marks
        )
        or sum((p for _, p in marks), Fraction(0)) != 1
        or len({k for k, _ in marks}) != len(marks)
    ):
        raise ValueError(
            "nonnegative event mean and unique normalized mark law required"
        )
    mean = event_mean * sum((k * p for k, p in marks), Fraction(0))
    variance = event_mean * sum((k * k * p for k, p in marks), Fraction(0))
    intensities = tuple(
        sorted((k, event_mean * p) for k, p in marks if k > 0 and event_mean * p > 0)
    )
    return mean, variance, intensities


def proportion_variance(
    p: Fraction,
    size: int,
    correlation: Fraction,
    cluster_count_law: tuple[tuple[int, Fraction], ...],
) -> Fraction:
    """Exact taxon-proportion variance for independent equal-sized clusters."""
    if (
        not isinstance(p, Fraction)
        or not 0 <= p <= 1
        or type(size) is not int
        or not 1 <= size <= 100
        or not isinstance(correlation, Fraction)
        or not 0 <= correlation <= 1
        or not cluster_count_law
        or any(
            type(k) is not int or k < 1 or not isinstance(w, Fraction) or w < 0
            for k, w in cluster_count_law
        )
        or len({k for k, _ in cluster_count_law}) != len(cluster_count_law)
        or sum((w for _, w in cluster_count_law), Fraction(0)) != 1
    ):
        raise ValueError(
            "valid composition, cluster size, dependence and positive count law required"
        )
    expected_inverse = sum((w / k for k, w in cluster_count_law), Fraction(0))
    return p * (1 - p) * (1 + (size - 1) * correlation) * expected_inverse / size


def cross_lake_covariance(
    event_mean: Fraction,
    event_variance: Fraction,
    mean_left: Fraction,
    mean_right: Fraction,
    joint_mark_mean: Fraction,
) -> Fraction:
    """Conditional marked-sum covariance from supplied jointly valid mark moments."""
    if any(
        not isinstance(x, Fraction) or x < 0
        for x in (event_mean, event_variance, mean_left, mean_right, joint_mark_mean)
    ):
        raise ValueError("nonnegative exact event and mark moments required")
    return (
        event_mean * (joint_mark_mean - mean_left * mean_right)
        + event_variance * mean_left * mean_right
    )
