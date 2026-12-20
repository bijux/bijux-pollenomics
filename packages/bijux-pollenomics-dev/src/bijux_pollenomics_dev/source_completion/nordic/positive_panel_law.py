"""Exact conditional count probabilities under a declared fixed-effort law.

The calculation is conditional on caller-specified weights and iid draws. It
neither estimates a source's pollen probabilities nor authenticates its counts.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from math import factorial


@dataclass(frozen=True)
class FixedPanelLaw:
    """Integer categorical weights, with outside-panel mass first."""

    weights: tuple[int, ...]
    effort: int
    sampling: str

    def __post_init__(self) -> None:
        """Refuse unsupported or mutable categorical-law inputs."""
        if type(self.weights) is not tuple:
            raise ValueError("weights must be an immutable tuple")
        if self.sampling != "fixed-iid":
            raise ValueError("only a fixed-effort iid law is supported")
        if (
            type(self.effort) is not int
            or not 0 <= self.effort <= 128
            or not 2 <= len(self.weights) <= 17
            or any(type(x) is not int or x < 0 or x >= 2**32 for x in self.weights)
            or sum(self.weights) == 0
        ):
            raise ValueError("invalid categorical weights or fixed effort")

    @property
    def admission(self) -> Fraction:
        """Return probability of at least one panel observation."""
        outside = Fraction(self.weights[0], sum(self.weights))
        return 1 - outside**self.effort

    def conditional_pmf(self, panel_counts: Sequence[int]) -> Fraction:
        """Return the complete panel-vector PMF conditional on admission.

        The unlisted count is the outside-panel category; a zero panel vector
        has conditional probability zero. For zero admission, no conditional
        distribution exists and the request is refused.
        """
        if self.admission == 0:
            raise ValueError("positive-panel conditioning has zero probability")
        if (
            len(panel_counts) != len(self.weights) - 1
            or any(type(x) is not int or x < 0 for x in panel_counts)
            or sum(panel_counts) > self.effort
        ):
            raise ValueError("invalid panel count vector")
        panel_total = sum(panel_counts)
        if panel_total == 0:
            return Fraction()
        outside_count = self.effort - panel_total
        coefficient = factorial(self.effort) // factorial(outside_count)
        for count in panel_counts:
            coefficient //= factorial(count)
        total = sum(self.weights)
        probability = (
            Fraction(coefficient) * Fraction(self.weights[0], total) ** outside_count
        )
        for weight, count in zip(self.weights[1:], panel_counts, strict=True):
            probability *= Fraction(weight, total) ** count
        return probability / self.admission

    def within_panel_pmf(self, panel_counts: Sequence[int]) -> Fraction:
        """Return panel composition counts conditional on their positive total."""
        if self.admission == 0:
            raise ValueError("positive-panel conditioning has zero probability")
        if (
            len(panel_counts) != len(self.weights) - 1
            or any(type(x) is not int or x < 0 for x in panel_counts)
            or not 0 < sum(panel_counts) <= self.effort
        ):
            raise ValueError("a valid positive panel count vector is required")
        coefficient = factorial(sum(panel_counts))
        for count in panel_counts:
            coefficient //= factorial(count)
        result = Fraction(coefficient)
        panel_weight = sum(self.weights[1:])
        for weight, count in zip(self.weights[1:], panel_counts, strict=True):
            result *= Fraction(weight, panel_weight) ** count
        return result

    def conditional_composition_mean(self) -> tuple[Fraction, ...]:
        """Return means of within-panel fractions under the stated iid law."""
        if self.admission == 0:
            raise ValueError("positive-panel conditioning has zero probability")
        total = sum(self.weights[1:])
        return tuple(Fraction(value, total) for value in self.weights[1:])


def admitted_weights(
    laws: Sequence[FixedPanelLaw], priors: Sequence[Fraction]
) -> tuple[Fraction, ...]:
    """Condition a caller-declared finite source mixture on panel admission."""
    if (
        len(laws) != len(priors)
        or not laws
        or any(type(p) is not Fraction or p < 0 for p in priors)
        or sum(priors, Fraction()) != 1
    ):
        raise ValueError(
            "source mixture must have matching nonnegative exact priors summing to one"
        )
    weighted = tuple(
        prior * law.admission for prior, law in zip(priors, laws, strict=True)
    )
    total = sum(weighted, Fraction())
    if total == 0:
        raise ValueError("mixture has zero probability of admission")
    return tuple(value / total for value in weighted)


def admitted_composition_mean(
    laws: Sequence[FixedPanelLaw], priors: Sequence[Fraction]
) -> tuple[Fraction, ...]:
    """Average conditional compositions using admitted source weights."""
    if not laws or any(len(law.weights) != len(laws[0].weights) for law in laws):
        raise ValueError("source laws must use the same panel axis")
    posterior = admitted_weights(laws, priors)
    result = [Fraction() for _ in laws[0].weights[1:]]
    for law, weight in zip(laws, posterior, strict=True):
        if weight:
            for index, value in enumerate(law.conditional_composition_mean()):
                result[index] += weight * value
    return tuple(result)


def pooled_iid_law(
    laws: Sequence[FixedPanelLaw], *, independent_across_samples: bool
) -> FixedPanelLaw:
    """Pool fixed efforts only under a caller-declared common iid probability law.

    Independent grains across sample boundaries are an additional premise; the
    source roster and numerical equality alone cannot establish independence.
    """
    if independent_across_samples is not True:
        raise ValueError("cross-sample independence must be explicitly declared")
    if not laws:
        raise ValueError("a nonempty set of sample laws is required")
    reference = tuple(Fraction(x, sum(laws[0].weights)) for x in laws[0].weights)
    if any(
        tuple(Fraction(x, sum(law.weights)) for x in law.weights) != reference
        for law in laws
    ):
        raise ValueError(
            "pooled sample laws must have the same full categorical probabilities"
        )
    return FixedPanelLaw(laws[0].weights, sum(law.effort for law in laws), "fixed-iid")
