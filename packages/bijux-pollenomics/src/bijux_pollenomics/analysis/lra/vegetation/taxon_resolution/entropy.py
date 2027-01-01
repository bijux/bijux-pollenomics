"""Sharp Shannon bounds for disjoint finite groups with symmetric caps."""

from dataclasses import dataclass
from fractions import Fraction
from math import isfinite, log


@dataclass(frozen=True)
class Group:
    """A source group, its total share and finite admissible fine taxa."""

    share: Fraction
    size: int
    cap: Fraction


def entropy(values: tuple[Fraction, ...]) -> float:
    """Shannon entropy in nats, with zero log zero defined as zero."""
    if not values or any(type(x) is not Fraction or x < 0 for x in values):
        raise ValueError("nonnegative exact proportions are required")
    if sum(values, Fraction()) != 1:
        raise ValueError("proportions must sum to one")
    return -sum(float(x) * (log(x.numerator) - log(x.denominator)) for x in values if x)


def allocations(
    groups: tuple[Group, ...],
) -> tuple[tuple[Fraction, ...], tuple[Fraction, ...]]:
    """Return attaining minimum and maximum entropy allocations.

    Within each group all admissible fine taxa have the same upper cap. The
    upper witness is uniform; the lower witness fills the cap greedily. The
    latter majorizes every feasible allocation, so concavity proves sharpness.
    """
    if not groups or any(
        type(g.share) is not Fraction
        or g.share < 0
        or type(g.size) is not int
        or g.size <= 0
        or type(g.cap) is not Fraction
        or g.cap <= 0
        or g.cap > 1
        or g.share > g.size * g.cap
        for g in groups
    ):
        raise ValueError("groups require feasible finite sizes and positive caps")
    if sum((g.share for g in groups), Fraction()) != 1:
        raise ValueError("group shares must sum to one")
    minimum: list[Fraction] = []
    maximum: list[Fraction] = []
    for group in groups:
        remaining = group.share
        for _ in range(group.size):
            component = min(group.cap, remaining)
            minimum.append(component)
            remaining -= component
            maximum.append(group.share / group.size)
    return tuple(minimum), tuple(maximum)


def aggregate(
    values: tuple[Fraction, ...], groups: tuple[tuple[int, ...], ...]
) -> tuple[Fraction, ...]:
    """Aggregate a complete disjoint partition of a declared taxon universe."""
    entropy(values)
    indices = [i for group in groups for i in group]
    if any(type(i) is not int for i in indices) or sorted(indices) != list(
        range(len(values))
    ):
        raise ValueError("groups must partition the declared taxon universe")
    if any(not group for group in groups):
        raise ValueError("empty reported groups are not admitted")
    return tuple(sum((values[i] for i in group), Fraction()) for group in groups)


def weighted_mean(entropies: tuple[float, ...], weights: tuple[Fraction, ...]) -> float:
    """Average site entropies using explicitly normalized region weights."""
    if (
        len(entropies) != len(weights)
        or not weights
        or any(not isfinite(value) or value < 0 for value in entropies)
        or any(type(w) is not Fraction or w < 0 for w in weights)
        or sum(weights, Fraction()) != 1
    ):
        raise ValueError("weights must be nonnegative, aligned and sum to one")
    return sum(
        float(weight) * value for weight, value in zip(weights, entropies, strict=True)
    )
