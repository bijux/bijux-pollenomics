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
            type(self.source) is not str
            or not self.source
            or self.source != self.source.strip()
            or not self.taxa
            or len(self.taxa) != len(self.shares)
            or any(
                type(name) is not str or not name or name != name.strip()
                for name in self.taxa
            )
            or len(set(self.taxa)) != len(self.taxa)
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
        type(target) is not str or not target or target != target.strip()
        for target in crosswalk.values()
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


def synthetic_uncertainty_svg() -> str:
    """Show exact shared and independently relaxed finite turnover ranges."""
    a = Observation(("a", "b"), (Fraction(1), Fraction()), ((0,), (1,)), "synthetic")
    b = Observation(("a", "b"), (Fraction(), Fraction(1)), ((0,), (1,)), "synthetic")
    crosswalk = {("synthetic", "a"): "a", ("synthetic", "b"): "b"}
    shared = bounds(((a, b), (b, a)), crosswalk)[:2]
    relaxed = bounds(((a, b), (b, a), (a, a), (b, b)), crosswalk)[:2]
    if shared != (Fraction(1), Fraction(1)) or relaxed != (Fraction(), Fraction(1)):
        raise AssertionError("the illustrated exact finite family changed")
    return """<svg xmlns="http://www.w3.org/2000/svg" width="520" height="140" role="img" aria-label="Synthetic ecological turnover: shared calibration is exactly one, independent relaxation spans zero to one">
<rect width="520" height="140" fill="white"/>
<text x="12" y="24">Total variation, synthetic joint states</text>
<line x1="190" y1="110" x2="470" y2="110" stroke="black"/>
<text x="186" y="130">0</text><text x="466" y="130">1</text>
<text x="12" y="58">Shared: [1, 1]</text><circle cx="470" cy="53" r="6" fill="#327957"/>
<text x="12" y="92">Relaxed: [0, 1]</text><line x1="190" y1="87" x2="470" y2="87" stroke="#536f83" stroke-width="8"/>
</svg>\n"""
