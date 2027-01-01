"""Exact covariance and fitted-estimator controls on two spatial cells."""

from fractions import Fraction


def national_variance(correlation: Fraction) -> Fraction:
    """Variance of the equal-area mean with unit marginal variances."""
    if not isinstance(correlation, Fraction) or not -1 <= correlation <= 1:
        raise ValueError("unit-diagonal covariance requires correlation in [-1,1]")
    return (1 + correlation) / 2


def fitted_mse(correlation: Fraction, noise_variance: Fraction) -> Fraction:
    """Actual MSE of the fixed fitted posterior mean Y₁/4 under true parameters."""
    national_variance(correlation)
    if not isinstance(noise_variance, Fraction) or noise_variance < 0:
        raise ValueError("noise variance must be a nonnegative exact fraction")
    return (5 + noise_variance + 4 * correlation) / 16


def support_svg() -> str:
    """Render the two equally weighted cells of the synthetic mask."""
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 100" role="img" '
        'aria-label="Synthetic equal-area two-cell national mask">'
        '<rect x="20" y="20" width="90" height="50" fill="#24689e"/>'
        '<rect x="110" y="20" width="90" height="50" fill="#91bdcf"/>'
        '<text x="35" y="49" fill="white">cell 1</text><text x="125" y="49">cell 2</text>'
        '<text x="22" y="90">equal weights: 1/2 each</text></svg>'
    )
