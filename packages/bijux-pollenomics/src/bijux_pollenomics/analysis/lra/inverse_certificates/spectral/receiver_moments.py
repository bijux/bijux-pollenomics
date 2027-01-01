"""Exact finite orthogonal-receiver minimax moment controls."""

from fractions import Fraction


def minimax_squared_error(
    target: tuple[Fraction, ...], observed_axes: tuple[int, ...], radius: Fraction
) -> Fraction:
    """Squared worst-case error on a signed Euclidean ball of declared radius.

    Observations are exact coordinate inner products along distinct orthonormal
    receiver kernels. The target is the inner product with ``target``. The
    estimator uses its observed projection; the squared residual norm times
    the squared radius is the global minimax squared error.
    """
    if (
        not target
        or any(type(value) is not Fraction for value in target)
        or type(radius) is not Fraction
        or radius < 0
        or any(
            type(index) is not int or not 0 <= index < len(target)
            for index in observed_axes
        )
        or len(set(observed_axes)) != len(observed_axes)
    ):
        raise ValueError(
            "exact target, nonnegative radius and distinct valid axes required"
        )
    seen = set(observed_axes)
    return (
        radius
        * radius
        * sum(
            (value * value for index, value in enumerate(target) if index not in seen),
            Fraction(),
        )
    )
