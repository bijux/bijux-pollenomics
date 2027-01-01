"""Exact canopy fibers and finite wind-regime alternatives."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class CanopyState:
    """One physically bounded cover and interception pair."""

    identity: str
    cover: Fraction
    interception: Fraction


def deposition(cover: Fraction, interception: Fraction) -> Fraction:
    """Return the normalized source integral for a constant unit kernel."""
    if any(type(x) is not Fraction or not 0 <= x <= 1 for x in (cover, interception)):
        raise ValueError("exact unit cover and interception are required")
    return cover * (1 - interception)


def _validated(
    states: tuple[CanopyState, ...],
) -> tuple[tuple[CanopyState, Fraction], ...]:
    if not isinstance(states, tuple) or not states:
        raise ValueError("a nonempty finite state family is required")
    names: set[str] = set()
    result = []
    for state in states:
        if (
            not isinstance(state, CanopyState)
            or type(state.identity) is not str
            or not state.identity
            or state.identity != state.identity.strip()
            or state.identity in names
        ):
            raise ValueError("unique canonical state identities are required")
        names.add(state.identity)
        result.append((state, deposition(state.cover, state.interception)))
    return tuple(result)


def deposition_bounds(
    states: tuple[CanopyState, ...],
) -> tuple[Fraction, Fraction, tuple[str, ...], tuple[str, ...]]:
    """Optimize deposition over one jointly specified nonempty finite family."""
    outcomes = _validated(states)
    lo, hi = min(v for _, v in outcomes), max(v for _, v in outcomes)
    return (
        lo,
        hi,
        tuple(s.identity for s, v in outcomes if v == lo),
        tuple(s.identity for s, v in outcomes if v == hi),
    )


def fiber(
    states: tuple[CanopyState, ...], observed: Fraction, anchor: Fraction | None = None
) -> tuple[Fraction, Fraction, tuple[str, ...], tuple[str, ...]] | None:
    """Find exact cover bounds over supplied joint states, optionally with canopy data."""
    if type(observed) is not Fraction or observed < 0:
        raise ValueError("an exact nonnegative observation is required")
    if anchor is not None and (type(anchor) is not Fraction or not 0 <= anchor <= 1):
        raise ValueError("canopy anchor must lie in the unit interval")
    matches: list[tuple[str, Fraction]] = []
    for state, actual in _validated(states):
        if actual == observed and (anchor is None or state.interception == anchor):
            matches.append((state.identity, state.cover))
    if not matches:
        return None
    lo, hi = min(v for _, v in matches), max(v for _, v in matches)
    return (
        lo,
        hi,
        tuple(n for n, v in matches if v == lo),
        tuple(n for n, v in matches if v == hi),
    )


def wind_response(
    cover: tuple[Fraction, Fraction], direction: str
) -> tuple[Fraction, Fraction]:
    """Evaluate two finite taxa under direction 0 or π with amplitude 1/3."""
    if (
        not isinstance(cover, tuple)
        or len(cover) != 2
        or any(type(x) is not Fraction or x < 0 for x in cover)
        or sum(cover, Fraction()) > 1
        or direction not in ("zero", "pi")
    ):
        raise ValueError(
            "a feasible two-taxon simplex and stated wind direction are required"
        )
    factor = Fraction(4, 3) if direction == "zero" else Fraction(2, 3)
    return cover[0] * factor, cover[1] * factor
