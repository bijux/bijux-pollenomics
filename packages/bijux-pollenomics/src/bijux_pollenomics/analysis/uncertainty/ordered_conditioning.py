"""Exact conditioning on a joint chronology-ordering event."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class AgePair:
    """One joint discrete age pair, probability and event membership."""

    first: int
    second: int
    mass: Fraction
    event: bool


def condition_order(
    law: tuple[AgePair, ...],
) -> tuple[Fraction, Fraction, Fraction, Fraction]:
    """Return order mass, event probability and each conditional age-one marginal."""
    if not law or any(
        not isinstance(s, AgePair)
        or type(s.first) is not int
        or s.first not in (0, 1)
        or type(s.second) is not int
        or s.second not in (0, 1)
        or type(s.mass) is not Fraction
        or s.mass < 0
        or type(s.event) is not bool
        for s in law
    ):
        raise ValueError("a complete exact binary-age probability law is required")
    if sum((s.mass for s in law), Fraction()) != 1:
        raise ValueError("the joint law must sum to one")
    admitted = tuple(s for s in law if s.first <= s.second)
    mass = sum((s.mass for s in admitted), Fraction())
    if not mass:
        raise ValueError("ordering event has zero probability")
    return (
        mass,
        sum((s.mass for s in admitted if s.event), Fraction()) / mass,
        sum((s.mass for s in admitted if s.first == 1), Fraction()) / mass,
        sum((s.mass for s in admitted if s.second == 1), Fraction()) / mass,
    )
