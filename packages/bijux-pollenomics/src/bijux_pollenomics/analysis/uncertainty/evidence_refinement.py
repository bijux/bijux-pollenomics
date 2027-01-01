"""Finite claim bounds under additional compatible evidence."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class State:
    """One model-owned state and its value for a fixed scientific estimand."""

    identity: str
    value: Fraction


def bounds_after_refinement(
    states: tuple[State, ...], retained: tuple[str, ...], *, estimand: str
) -> tuple[tuple[Fraction, Fraction], tuple[Fraction, Fraction]]:
    """Return original and refined extrema for one unchanged finite estimand."""
    if (
        not isinstance(estimand, str)
        or not estimand.strip()
        or estimand != estimand.strip()
        or not states
        or any(
            not isinstance(s, State)
            or not isinstance(s.identity, str)
            or not s.identity.strip()
            or s.identity != s.identity.strip()
            or type(s.value) is not Fraction
            for s in states
        )
    ):
        raise ValueError(
            "a named fixed estimand and complete exact states are required"
        )
    if len({s.identity for s in states}) != len(states):
        raise ValueError("state identities must be distinct")
    if not retained:
        raise ValueError("model–evidence conflict: no state remains")
    if any(not isinstance(name, str) for name in retained) or len(set(retained)) != len(
        retained
    ):
        raise ValueError("retained identities must be distinct strings")
    by_id = {s.identity: s.value for s in states}
    if any(name not in by_id for name in retained):
        raise ValueError("refinement must be a subset of original states")
    original = tuple(s.value for s in states)
    subset = tuple(by_id[name] for name in retained)
    return (min(original), max(original)), (min(subset), max(subset))
