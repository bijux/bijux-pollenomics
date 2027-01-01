"""Finite joint turnover identification under source-specific groupings."""

from dataclasses import dataclass
from fractions import Fraction

from .entropy import aggregate


@dataclass(frozen=True)
class Observation:
    """A composition and a supported, source-owned partition of its taxa."""

    taxa: tuple[str, ...]
    shares: tuple[Fraction, ...]
    groups: tuple[tuple[int, ...], ...]
    source: str

    def __post_init__(self) -> None:
        if (
            not self.source
            or not self.taxa
            or len(self.taxa) != len(self.shares)
            or len(set(self.taxa)) != len(self.taxa)
            or any(not name for name in self.taxa)
        ):
            raise ValueError("unique named taxa and source are required")
        aggregate(self.shares, self.groups)

    def reported(self) -> tuple[Fraction, ...]:
        """Evaluate the source's partition on its own fine universe."""
        return aggregate(self.shares, self.groups)


def distance(
    first: Observation, second: Observation, crosswalk: dict[tuple[str, str], str]
) -> Fraction:
    """Total variation over a qualified common universe; missing taxa are zero.

    A crosswalk must explicitly map every source concept. Several source names
    may map to one qualified common concept, but no identity is inferred by
    matching names or source position.
    """
    names = {(obs.source, name) for obs in (first, second) for name in obs.taxa}
    if not names.issubset(crosswalk) or any(
        not target for target in crosswalk.values()
    ):
        raise ValueError("a complete explicit concept crosswalk is required")

    def map_state(obs: Observation) -> dict[str, Fraction]:
        result: dict[str, Fraction] = {}
        for name, share in zip(obs.taxa, obs.shares, strict=True):
            key = crosswalk[(obs.source, name)]
            result[key] = result.get(key, Fraction()) + share
        return result

    left, right = map_state(first), map_state(second)
    return (
        sum(
            (
                abs(left.get(k, Fraction()) - right.get(k, Fraction()))
                for k in left.keys() | right.keys()
            ),
            Fraction(),
        )
        / 2
    )


def bounds(
    pairs: tuple[tuple[Observation, Observation], ...],
    crosswalk: dict[tuple[str, str], str],
) -> tuple[
    Fraction, Fraction, tuple[Observation, Observation], tuple[Observation, Observation]
]:
    """Enumerate a nonempty declared joint family and return attaining bounds."""
    if not pairs:
        raise ValueError("the joint feasible family cannot be empty")
    distances = tuple(distance(left, right, crosswalk) for left, right in pairs)
    low, high = min(distances), max(distances)
    return low, high, pairs[distances.index(low)], pairs[distances.index(high)]
