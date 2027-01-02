"""Exact finite diagonal controls for a declared Tikhonov inverse.

These are represented rational operators, not a certificate for LOVE or
for a physical pollen transport operator.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class SpectralCase:
    """One rational diagonal operator, source and bounded observation error."""

    singular_values: tuple[Fraction, ...]
    source: tuple[Fraction, ...]
    noise: tuple[Fraction, ...]
    source_radius: Fraction
    noise_radius: Fraction
    alpha: Fraction
    qualification: str


@dataclass(frozen=True, slots=True)
class SpectralResult:
    """Exact represented signal, observation, estimate and squared errors."""

    signal: tuple[Fraction, ...]
    observation: tuple[Fraction, ...]
    estimate: tuple[Fraction, ...]
    error_squared: Fraction
    upper_bound_squared: Fraction


def _norm_squared(values: tuple[Fraction, ...]) -> Fraction:
    return sum((value * value for value in values), Fraction())


def evaluate(case: SpectralCase) -> SpectralResult:
    """Evaluate exact finite controls for ν=1/2 or 1 without inventing roots.

    The source condition is θ=(K*K)^ν w, with Euclidean bounds on w and
    observation error. The squared bound is the conservative consequence
    `2(A²+B²)` of the usual error bound `A+B`; it does not depend on a
    floating-point square root.
    """
    if (
        type(case) is not SpectralCase
        or not case.singular_values
        or not isinstance(case.singular_values, tuple)
        or not isinstance(case.source, tuple)
        or not isinstance(case.noise, tuple)
        or len(case.singular_values) != len(case.source)
        or len(case.source) != len(case.noise)
        or any(
            type(value) is not Fraction
            for value in (
                *case.singular_values,
                *case.source,
                *case.noise,
                case.source_radius,
                case.noise_radius,
                case.alpha,
            )
        )
        or any(not 0 <= value <= 1 for value in case.singular_values)
        or case.source_radius <= 0
        or case.noise_radius < 0
        or case.alpha <= 0
        or case.qualification not in {"half", "one"}
    ):
        raise ValueError("valid aligned rational spectral inputs are required")
    if _norm_squared(case.source) > case.source_radius**2:
        raise ValueError("source-condition radius is exceeded")
    if _norm_squared(case.noise) > case.noise_radius**2:
        raise ValueError("declared deterministic noise bound is exceeded")
    powers = tuple(
        value if case.qualification == "half" else value**2
        for value in case.singular_values
    )
    signal = tuple(
        power * source for power, source in zip(powers, case.source, strict=True)
    )
    observation = tuple(
        sigma * signal_value + error
        for sigma, signal_value, error in zip(
            case.singular_values, signal, case.noise, strict=True
        )
    )
    estimate = tuple(
        sigma * value / (sigma**2 + case.alpha)
        for sigma, value in zip(case.singular_values, observation, strict=True)
    )
    error_squared = _norm_squared(
        tuple(value - target for value, target in zip(estimate, signal, strict=True))
    )
    bias_bound_squared = (
        case.alpha if case.qualification == "half" else case.alpha**2
    ) * case.source_radius**2
    noise_bound_squared = case.noise_radius**2 / (4 * case.alpha)
    return SpectralResult(
        signal,
        observation,
        estimate,
        error_squared,
        2 * (bias_bound_squared + noise_bound_squared),
    )


def verify(case: SpectralCase, result: SpectralResult) -> bool:
    """Independently reconstruct the rational operator and error inequality."""
    if type(case) is not SpectralCase or type(result) is not SpectralResult:
        return False
    if any(
        type(x) is not tuple
        for x in (
            case.singular_values,
            case.source,
            case.noise,
            result.signal,
            result.observation,
            result.estimate,
        )
    ):
        return False
    if any(
        type(x) is not Fraction
        for x in (
            *result.signal,
            *result.observation,
            *result.estimate,
            result.error_squared,
            result.upper_bound_squared,
            case.source_radius,
            case.noise_radius,
            case.alpha,
        )
    ):
        return False
    try:
        if (
            not case.singular_values
            or len(case.singular_values) != len(case.source)
            or len(case.source) != len(case.noise)
            or case.qualification not in {"half", "one"}
            or case.alpha <= 0
            or case.source_radius <= 0
            or case.noise_radius < 0
            or any(
                type(x) is not Fraction
                for x in (*case.singular_values, *case.source, *case.noise)
            )
            or any(x < 0 or x > 1 for x in case.singular_values)
        ):
            return False
        if sum(x * x for x in case.source) > case.source_radius * case.source_radius:
            return False
        if sum(x * x for x in case.noise) > case.noise_radius * case.noise_radius:
            return False
        signal = tuple(
            (sigma if case.qualification == "half" else sigma * sigma) * source
            for sigma, source in zip(case.singular_values, case.source, strict=True)
        )
        observation = tuple(
            sigma * x + error
            for sigma, x, error in zip(
                case.singular_values, signal, case.noise, strict=True
            )
        )
        estimate = tuple(
            sigma * y / (sigma * sigma + case.alpha)
            for sigma, y in zip(case.singular_values, observation, strict=True)
        )
        error_squared = sum((x - y) ** 2 for x, y in zip(signal, estimate, strict=True))
        bias = case.alpha if case.qualification == "half" else case.alpha * case.alpha
        bound = 2 * (
            bias * case.source_radius * case.source_radius
            + case.noise_radius * case.noise_radius / (4 * case.alpha)
        )
        return (
            result.signal == signal
            and result.observation == observation
            and result.estimate == estimate
            and result.error_squared == error_squared
            and result.upper_bound_squared == bound
            and error_squared <= bound
        )
    except (ArithmeticError, TypeError, ValueError):
        return False
