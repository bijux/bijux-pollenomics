"""Conditional variance controls for clustered and unequally sampled alleles."""

from fractions import Fraction


def cluster_variance(
    mean: Fraction, cluster_covariance: Fraction, clusters: int, per_cluster: int
) -> Fraction:
    """Variance of the mean under independent exchangeable cemetery clusters."""
    if (
        type(mean) is not Fraction
        or not 0 < mean < 1
        or type(cluster_covariance) is not Fraction
        or not 0 <= cluster_covariance <= mean * (1 - mean)
        or type(clusters) is not int
        or clusters <= 0
        or type(per_cluster) is not int
        or per_cluster <= 0
    ):
        raise ValueError("valid mean, covariance and positive cluster counts required")
    marginal = mean * (1 - mean)
    return cluster_covariance / clusters + (marginal - cluster_covariance) / (
        clusters * per_cluster
    )


def independent_ht_variance(
    mean: Fraction, inclusion: tuple[Fraction, ...]
) -> Fraction:
    """Variance of a fixed-frame Horvitz–Thompson mean for independent units."""
    if (
        type(mean) is not Fraction
        or not 0 < mean < 1
        or not isinstance(inclusion, tuple)
        or not inclusion
        or any(type(p) is not Fraction or not 0 < p <= 1 for p in inclusion)
    ):
        raise ValueError(
            "a valid mean and positive exact inclusion probabilities are required"
        )
    return (
        sum((mean / p - mean**2 for p in inclusion), Fraction()) / len(inclusion) ** 2
    )


def selected_cluster_mean(
    states: tuple[tuple[Fraction, Fraction, Fraction], ...],
) -> Fraction:
    """Mix cluster allele probabilities after state-dependent inclusion."""
    if (
        not isinstance(states, tuple)
        or not states
        or any(
            not isinstance(row, tuple)
            or len(row) != 3
            or any(type(value) is not Fraction or not 0 <= value <= 1 for value in row)
            for row in states
        )
        or sum((row[1] for row in states), Fraction()) != 1
    ):
        raise ValueError("exact probability states with normalized masses are required")
    selected_mass = sum((mass * inclusion for _, mass, inclusion in states), Fraction())
    if not selected_mass:
        raise ValueError("selected cluster population has zero support")
    return (
        sum(
            (allele * mass * inclusion for allele, mass, inclusion in states),
            Fraction(),
        )
        / selected_mass
    )
