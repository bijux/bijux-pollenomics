"""Exact one-dimensional uncertainty-to-basin interval controls."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Basin:
    """A named closed synthetic basin interval on a common axis."""

    identity: str
    left: Fraction
    right: Fraction


def distance_bounds(
    uncertainty: tuple[Fraction, Fraction], basin: Basin
) -> tuple[Fraction, Fraction]:
    """Return sharp minimum and maximum point-to-interval distances."""
    if (
        not isinstance(uncertainty, tuple)
        or len(uncertainty) != 2
        or any(type(x) is not Fraction for x in uncertainty)
        or uncertainty[0] > uncertainty[1]
        or not isinstance(basin, Basin)
        or not isinstance(basin.identity, str)
        or not basin.identity.strip()
        or basin.identity != basin.identity.strip()
        or type(basin.left) is not Fraction
        or type(basin.right) is not Fraction
        or basin.left > basin.right
    ):
        raise ValueError("ordered exact intervals and a named basin are required")
    low, high = uncertainty
    minimum = max(Fraction(), basin.left - high, low - basin.right)
    maximum = max(
        Fraction(),
        basin.left - low,
        low - basin.right,
        basin.left - high,
        high - basin.right,
    )
    return minimum, maximum


def candidates(
    uncertainty: tuple[Fraction, Fraction],
    basins: tuple[Basin, ...],
    *,
    exhaustive: bool,
) -> tuple[str, tuple[str, ...]]:
    """Classify intersecting candidates relative to an explicitly qualified frame."""
    if (
        not isinstance(basins, tuple)
        or not basins
        or any(not isinstance(b, Basin) for b in basins)
        or type(exhaustive) is not bool
    ):
        raise ValueError("a declared nonempty basin frame is required")
    bounds = tuple((b.identity, distance_bounds(uncertainty, b)) for b in basins)
    if len({name for name, _ in bounds}) != len(bounds):
        raise ValueError("basin identities must be distinct")
    possible = tuple(sorted(name for name, (lo, _) in bounds if lo == 0))
    if not exhaustive:
        return "unresolved", possible
    if len(possible) == 1:
        return "unique-in-frame", possible
    if not possible:
        return "no-match-in-frame", possible
    return "ambiguous", possible
