"""Information in two log-accumulation observations with shared error."""

from fractions import Fraction
from math import exp, isfinite


def correlation_information(
    rho: Fraction, shared_variance: Fraction, independent_variance: Fraction
) -> Fraction:
    """Exact Fisher information for rho with unknown, orthogonal common mean.

    The Gaussian covariance has diagonal 1+shared+independent and
    off-diagonal rho+shared. Both variance components are held fixed.
    """
    if (
        any(
            type(x) is not Fraction
            for x in (rho, shared_variance, independent_variance)
        )
        or not 0 <= rho <= 1
        or shared_variance < 0
        or independent_variance <= 0
    ):
        raise ValueError(
            "unit correlation and qualified nonnegative/positive variances required"
        )
    a = 1 + shared_variance + independent_variance
    b = rho + shared_variance
    return ((1 / (a + b) ** 2) + (1 / (a - b) ** 2)) / 2


def length_information(
    separation: float,
    length: float,
    shared_variance: float,
    independent_variance: float,
) -> float:
    """Evaluate the analytic Fisher information for exponential-kernel length.

    This floating-point diagnostic is not a directed-rounding certificate.
    Unrepresentable intermediate values are rejected instead of being
    mistaken for a design with exactly zero information.
    """
    values = (separation, length, shared_variance, independent_variance)
    if (
        any(type(x) is not float or not isfinite(x) for x in values)
        or separation < 0
        or length <= 0
        or shared_variance < 0
        or independent_variance <= 0
    ):
        raise ValueError("finite separation, length and noise variances are required")
    if separation == 0:
        return 0.0
    try:
        rho = exp(-separation / length)
        a = 1.0 + shared_variance + independent_variance
        b = rho + shared_variance
        derivative = rho * (separation / length) / length
        information = derivative**2 * (1 / (a + b) ** 2 + 1 / (a - b) ** 2) / 2
    except (OverflowError, ZeroDivisionError) as error:
        raise ValueError("information is not representable as a float") from error
    if rho == 0 or not isfinite(information) or information == 0:
        raise ValueError("information is not representable as a float")
    return information
