"""Exact sampled change detection under bounded additive observation error."""

from fractions import Fraction


def detect(
    values: tuple[Fraction | None, ...], threshold: Fraction
) -> tuple[int, ...] | None:
    """Report right-sample indices of differences exceeding a strict threshold."""
    if (
        not isinstance(values, tuple)
        or type(threshold) is not Fraction
        or threshold <= 0
        or len(values) < 2
    ):
        raise ValueError(
            "a positive exact threshold and at least two samples are required"
        )
    if any(v is not None and type(v) is not Fraction for v in values):
        raise ValueError("samples must be exact fractions or missing")
    if any(v is None for v in values):
        return None
    complete = tuple(v for v in values if v is not None)
    return tuple(
        i
        for i in range(1, len(complete))
        if abs(complete[i] - complete[i - 1]) > threshold
    )


def hypotheses(
    signal: tuple[Fraction, ...],
    observations: tuple[Fraction, ...],
    error: Fraction,
    minimum_jump: Fraction,
    minimum_segment: int,
    threshold: Fraction,
) -> bool:
    """Check all finite sample and threshold hypotheses for exact recovery."""
    if (
        not isinstance(signal, tuple)
        or not isinstance(observations, tuple)
        or len(signal) < 2
        or len(signal) != len(observations)
        or any(type(v) is not Fraction or not 0 <= v <= 1 for v in signal)
        or any(type(v) is not Fraction for v in observations)
        or any(type(v) is not Fraction for v in (error, minimum_jump, threshold))
        or error < 0
        or minimum_jump <= 0
        or threshold <= 0
        or type(minimum_segment) is not int
        or minimum_segment < 1
    ):
        raise ValueError(
            "valid finite signals and exact bounded-error assumptions required"
        )
    if not 2 * error < threshold < minimum_jump - 2 * error:
        return False
    if any(abs(a - b) > error for a, b in zip(signal, observations, strict=True)):
        return False
    jumps = tuple(i for i in range(1, len(signal)) if signal[i] != signal[i - 1])
    if any(abs(signal[i] - signal[i - 1]) < minimum_jump for i in jumps):
        return False
    boundaries = (0, *jumps, len(signal))
    return all(
        right - left >= minimum_segment
        for left, right in zip(boundaries, boundaries[1:], strict=False)
    )


def averaged_step(time: Fraction, onset: Fraction, width: Fraction) -> Fraction:
    """Causal uniform-kernel average of a unit step on the whole time line."""
    if any(type(v) is not Fraction for v in (time, onset, width)) or width <= 0:
        raise ValueError(
            "exact times and a strictly positive kernel width are required"
        )
    return min(Fraction(1), max(Fraction(), (time - onset) / width))


def gaussian_kl(mean_difference: Fraction, sigma_squared: Fraction) -> Fraction:
    """KL divergence of equal-variance scalar Gaussians with exact means."""
    if (
        type(mean_difference) is not Fraction
        or type(sigma_squared) is not Fraction
        or sigma_squared <= 0
    ):
        raise ValueError("a positive exact observation variance is required")
    return mean_difference * mean_difference / (2 * sigma_squared)
