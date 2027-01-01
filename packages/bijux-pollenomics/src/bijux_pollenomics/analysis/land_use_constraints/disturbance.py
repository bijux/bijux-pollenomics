"""Compare finite disturbance histories under a declared smoothing operator."""

from dataclasses import dataclass
from fractions import Fraction
from itertools import product

from bijux_pollenomics.analysis.chronology.mixing.operators import (
    full_convolution,
    probability_kernel,
)


@dataclass(frozen=True, slots=True)
class Scenario:
    """One admissible forcing and its explicitly chosen ecological response."""

    identity: str
    forcing: tuple[Fraction, ...]
    response: tuple[Fraction, ...]


@dataclass(frozen=True, slots=True)
class Comparison:
    """Closest finite pair and its maximum absolute difference at sampled bins."""

    first: str
    second: str
    distance: Fraction
    error_balls_overlap: bool


def compare_families(
    first: tuple[Scenario, ...],
    second: tuple[Scenario, ...],
    kernel: tuple[Fraction, ...],
    sample_indices: tuple[int, ...],
    error: Fraction,
) -> Comparison:
    """Find the global closest pair in two finite admitted response families.

    Both families must use a common forcing horizon and intensity, ecological
    response length, complete finite kernel, and observation schedule. Error
    is the radius of each deterministic L-infinity observation ball.
    """
    probability_kernel(kernel)
    if (
        not first
        or not second
        or not isinstance(error, Fraction)
        or error < 0
        or not sample_indices
        or len(set(sample_indices)) != len(sample_indices)
    ):
        raise ValueError("Nonempty families, observation bins and error are required")
    scenarios = first + second
    if any(
        not isinstance(s.identity, str) or not s.identity.strip() for s in scenarios
    ):
        raise ValueError("Scenario identities must be nonempty strings")
    if len({s.identity for s in scenarios}) != len(scenarios):
        raise ValueError("Scenario identities must be unique")
    horizon = len(scenarios[0].forcing)
    response_length = len(scenarios[0].response)
    if not horizon or not response_length:
        raise ValueError("Forcing and response support must be nonempty")
    for s in scenarios:
        if (
            not s.identity
            or len(s.forcing) != horizon
            or len(s.response) != response_length
            or any(not isinstance(x, Fraction) or x < 0 for x in s.forcing)
            or any(not isinstance(x, Fraction) for x in s.response)
            or sum(s.forcing) != sum(scenarios[0].forcing)
        ):
            raise ValueError(
                "Scenarios need common support and nonnegative equal forcing"
            )
    output_length = response_length + len(kernel) - 1
    if any(type(i) is not int or not 0 <= i < output_length for i in sample_indices):
        raise ValueError("Sample bins must lie in complete response support")
    observations = {
        s.identity: tuple(
            full_convolution(s.response, kernel)[i] for i in sample_indices
        )
        for s in scenarios
    }
    distance, a, b = min(
        (
            max(
                abs(x - y)
                for x, y in zip(
                    observations[a.identity], observations[b.identity], strict=True
                )
            ),
            a.identity,
            b.identity,
        )
        for a, b in product(first, second)
    )
    return Comparison(a, b, distance, distance <= 2 * error)
