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
