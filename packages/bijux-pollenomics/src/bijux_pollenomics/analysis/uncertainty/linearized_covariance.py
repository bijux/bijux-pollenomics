"""Exact two-variable covariance propagation for a declared linearization."""

from fractions import Fraction


def contrast_variance(
    observation_variance: Fraction,
    regional_variance: Fraction,
    covariance: Fraction,
    observation_gradient: Fraction,
    regional_gradient: Fraction,
) -> Fraction:
    """Evaluate gᵀΣg after checking the full two-variable covariance is PSD."""
    values = (
        observation_variance,
        regional_variance,
        covariance,
        observation_gradient,
        regional_gradient,
    )
    if (
        any(type(x) is not Fraction for x in values)
        or observation_variance < 0
        or regional_variance < 0
        or covariance**2 > observation_variance * regional_variance
    ):
        raise ValueError(
            "exact gradients and a positive-semidefinite covariance are required"
        )
    return (
        observation_gradient**2 * observation_variance
        + 2 * observation_gradient * regional_gradient * covariance
        + regional_gradient**2 * regional_variance
    )
