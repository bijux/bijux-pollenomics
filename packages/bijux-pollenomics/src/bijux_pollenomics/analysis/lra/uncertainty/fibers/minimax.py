"""Exact finite observation fibers and target moduli."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class State:
    """One named joint synthetic observation and ecological contrast."""

    identity: str
    observation: Fraction
    target: Fraction


def _validate(states: tuple[State, ...], radius: Fraction) -> None:
    if (
        not states
        or not isinstance(radius, Fraction)
        or radius < 0
        or any(
            not isinstance(s, State)
            or not isinstance(s.identity, str)
            or not s.identity
            or s.identity != s.identity.strip()
            or not isinstance(s.observation, Fraction)
            or not isinstance(s.target, Fraction)
            for s in states
        )
    ):
        raise ValueError("nonempty named exact states and nonnegative radius required")
    if len({s.identity for s in states}) != len(states):
        raise ValueError("state identities must be distinct")


def fiber_range(
    states: tuple[State, ...], observation: Fraction, epsilon: Fraction
) -> tuple[Fraction, Fraction] | None:
    """Return exact attainable target extrema or None for an empty fiber."""
    _validate(states, epsilon)
    if not isinstance(observation, Fraction):
        raise ValueError("observation must be an exact fraction")
    values = tuple(
        s.target for s in states if abs(s.observation - observation) <= epsilon
    )
    return (min(values), max(values)) if values else None


def modulus(states: tuple[State, ...], delta: Fraction) -> Fraction:
    """Return the exact finite target modulus at observation distance delta."""
    _validate(states, delta)
    return max(
        abs(a.target - b.target)
        for a in states
        for b in states
        if abs(a.observation - b.observation) <= delta
    )
