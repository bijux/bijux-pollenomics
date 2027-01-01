"""Exact finite controls for mixtures of source-to-receiver kernels.

These kernels have three synthetic source cells and one receiver. They are
probability vectors, not physical GPM or LSM kernels. For parameter t in
[0, 1], the nonlinear family is (t², t(1−t), 1−t). A mixture belongs to that
family exactly when its weighted second moment equals the square of its
weighted first moment. The final component fixes the candidate parameter.

The maintained analytical LOVE preparation passes its selected
``distance_weighting`` as ``dwm`` to ``LOVEr``, which uses that method for
``DispersalFactorK``. These controls make no claim that it samples a mixture
of physical kernels or that other workflows cannot perform model averaging.
Physical realizability requires an independently qualified kernel family,
receiver geometry, source domain and model-averaging policy.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class MixtureCertificate:
    """Exact mixture and the only possible parameter for an equal kernel."""

    weights: tuple[Fraction, Fraction, Fraction]
    candidate_parameter: Fraction
    second_moment_excess: Fraction

    def __post_init__(self) -> None:
        """Reject fields that cannot describe a normalized finite mixture."""
        if (
            type(self.weights) is not tuple
            or len(self.weights) != 3
            or any(not isinstance(value, Fraction) for value in self.weights)
            or not isinstance(self.candidate_parameter, Fraction)
            or not isinstance(self.second_moment_excess, Fraction)
            or not 0 <= self.candidate_parameter <= 1
        ):
            raise ValueError("Mixture certificate requires exact bounded fractions")
        first, second, third = self.weights
        mean = self.candidate_parameter
        if (
            min(self.weights) < 0
            or sum(self.weights, Fraction(0)) != 1
            or third != 1 - mean
            or second != mean - first
            or self.second_moment_excess != first - mean * mean
            or self.second_moment_excess < 0
        ):
            raise ValueError("Mixture certificate fields are inconsistent")

    @property
    def represented_by_single_kernel(self) -> bool:
        """Report equality with the unique candidate in the synthetic family."""
        return self.second_moment_excess == 0


def certify_mixture(
    components: Iterable[tuple[Fraction, Fraction]],
) -> MixtureCertificate:
    """Classify a finite normalized mixture using exact rational arithmetic.

    Each pair is (parameter, mixture weight). Zero-weight components are
    allowed but remain subject to the parameter domain. The comparison is
    equality of the complete kernel, not equality for one chosen source.
    """
    rows = tuple(components)
    if not rows:
        raise ValueError("A mixture requires at least one component")
    if any(
        not isinstance(parameter, Fraction)
        or not isinstance(weight, Fraction)
        or parameter < 0
        or parameter > 1
        or weight < 0
        for parameter, weight in rows
    ):
        raise ValueError("Parameters and weights must be nonnegative exact fractions")
    if sum((weight for _, weight in rows), Fraction(0)) != 1:
        raise ValueError("Mixture weights must sum exactly to one")
    mean = sum((parameter * weight for parameter, weight in rows), Fraction(0))
    second = sum(
        (parameter * parameter * weight for parameter, weight in rows), Fraction(0)
    )
    return MixtureCertificate(
        weights=(second, mean - second, 1 - mean),
        candidate_parameter=mean,
        second_moment_excess=second - mean * mean,
    )


def predict(
    weights: tuple[Fraction, Fraction, Fraction],
    source: tuple[Fraction, Fraction, Fraction],
) -> Fraction:
    """Evaluate one finite source, retaining exact equality of predictions."""
    if (
        len(weights) != 3
        or len(source) != 3
        or any(
            not isinstance(value, Fraction) or value < 0
            for value in (*weights, *source)
        )
    ):
        raise ValueError("Kernel and source must contain three nonnegative fractions")
    if sum(weights, Fraction(0)) != 1:
        raise ValueError("Kernel weights must sum exactly to one")
    return sum((a * b for a, b in zip(weights, source, strict=True)), Fraction(0))


def convex_kernel(parameter: Fraction) -> tuple[Fraction, Fraction, Fraction]:
    """Return a convex-family control on the same three source cells."""
    if not isinstance(parameter, Fraction) or not 0 <= parameter <= 1:
        raise ValueError("Parameter must be an exact fraction in [0, 1]")
    return parameter, Fraction(0), 1 - parameter
