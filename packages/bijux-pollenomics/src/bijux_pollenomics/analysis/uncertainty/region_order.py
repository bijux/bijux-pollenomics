"""Region comparisons on one finite shared-nuisance scenario family."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Scenario:
    """A common nuisance state and paired regional outputs."""

    identity: str
    first: Fraction | None
    second: Fraction | None


def difference_bounds(
    states: tuple[Scenario, ...],
) -> tuple[Fraction, Fraction, str, str]:
    """Return attained extrema and witnesses, refusing missing joint support."""
    if not states or any(
        not isinstance(s, Scenario)
        or not isinstance(s.identity, str)
        or not s.identity.strip()
        or s.identity != s.identity.strip()
        or type(s.first) is not Fraction
        or type(s.second) is not Fraction
        for s in states
    ):
        raise ValueError("named complete exact joint states are required")
    if len({s.identity for s in states}) != len(states):
        raise ValueError("scenario identities must be distinct")
    pairs: list[tuple[Fraction, str]] = []
    for state in states:
        if state.first is None or state.second is None:
            raise ValueError("complete joint states are required")
        pairs.append((state.first - state.second, state.identity))
    low = min(pairs)
    high = max(pairs)
    return low[0], high[0], low[1], high[1]
