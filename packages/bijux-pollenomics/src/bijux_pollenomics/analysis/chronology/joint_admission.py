"""Exact conditioning on paired chronology admission events."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class AgePair:
    """One joint younger/older BP realization and its probability mass."""

    identity: str
    younger: Fraction
    older: Fraction
    probability: Fraction


@dataclass(frozen=True)
class Conditioning:
    """Joint admission mass and event probabilities before and after admission."""

    admitted_mass: Fraction
    excluded_mass: Fraction
    unconditional_event: Fraction
    conditional_event: Fraction
    admitted_ids: tuple[str, ...]


def condition_ordered_ages(
    law: tuple[AgePair, ...], *, younger_event: Fraction
) -> Conditioning:
    """Condition on younger BP age <= older BP age in one complete joint law.

    The event is that the younger value equals ``younger_event``. No marginal
    resampling is performed, and a zero-probability admission is refused.
    Identifiers are declared draw identities, not proof of source provenance.
    """
    if not isinstance(law, tuple) or not law or type(younger_event) is not Fraction:
        raise ValueError("a nonempty exact joint probability law is required")
    if any(
        not isinstance(row, AgePair)
        or not isinstance(row.identity, str)
        or not row.identity.strip()
        or row.identity != row.identity.strip()
        or any(
            type(v) is not Fraction for v in (row.younger, row.older, row.probability)
        )
        or row.probability < 0
        for row in law
    ):
        raise ValueError("literal draw IDs, exact ages and nonnegative masses required")
    if len({row.identity for row in law}) != len(law):
        raise ValueError("joint draw identities must be unique")
    if sum((row.probability for row in law), Fraction()) != 1:
        raise ValueError("joint probability mass must sum exactly to one")
    admitted = tuple(
        row for row in law if row.younger <= row.older and row.probability > 0
    )
    mass = sum((row.probability for row in admitted), Fraction())
    if mass == 0:
        raise ValueError("joint chronology admission has zero probability")
    event = sum(
        (row.probability for row in law if row.younger == younger_event), Fraction()
    )
    joint_event = sum(
        (row.probability for row in admitted if row.younger == younger_event),
        Fraction(),
    )
    return Conditioning(
        mass,
        1 - mass,
        event,
        joint_event / mass,
        tuple(row.identity for row in admitted),
    )
