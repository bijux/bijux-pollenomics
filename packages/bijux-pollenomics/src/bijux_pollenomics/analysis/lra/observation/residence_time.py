"""Exact Nyquist-mode and finite-event residence-time controls."""

from fractions import Fraction

from bijux_pollenomics.analysis.chronology.mixing.operators import (
    full_convolution,
    probability_kernel,
)


def two_tap_nyquist(first_weight: Fraction) -> Fraction:
    """Return H(pi) for the normalized two-tap kernel (w,1-w)."""
    if type(first_weight) is not Fraction or not 0 <= first_weight <= 1:
        raise ValueError("first weight must be an exact probability")
    return 2 * first_weight - 1


def geometric_nyquist(ratio: Fraction) -> Fraction:
    """Return H(pi) for k_n=(1-r)r^n, n>=0, with 0<=r<1."""
    if type(ratio) is not Fraction or not 0 <= ratio < 1:
        raise ValueError("a geometric ratio in [0,1) is required")
    return (1 - ratio) / (1 + ratio)


def minimum_resolvable_amplitude(
    transfer: Fraction, error: Fraction
) -> Fraction | None:
    """Return infimum amplitude for separating plus/minus modes under error.

    With absolute observation error at most error, separation requires strict
    amplitude > returned value. None denotes a truly unobservable mode.
    """
    if type(transfer) is not Fraction or type(error) is not Fraction or error < 0:
        raise ValueError(
            "an exact transfer and nonnegative absolute error are required"
        )
    return error / abs(transfer) if transfer else None


def sampled_response(
    signal: tuple[Fraction, ...], kernel: tuple[Fraction, ...], indices: tuple[int, ...]
) -> tuple[Fraction, ...]:
    """Observe a finite zero-extended causal convolution at selected bins."""
    if any(type(x) is not Fraction or x < 0 for x in signal):
        raise ValueError("signal must be nonnegative and exact")
    probability_kernel(kernel)
    if (
        not signal
        or not indices
        or any(
            type(i) is not int or not 0 <= i < len(signal) + len(kernel) - 1
            for i in indices
        )
        or len(set(indices)) != len(indices)
    ):
        raise ValueError("valid nonempty distinct observation indices are required")
    output = full_convolution(signal, kernel)
    return tuple(output[i] for i in indices)
