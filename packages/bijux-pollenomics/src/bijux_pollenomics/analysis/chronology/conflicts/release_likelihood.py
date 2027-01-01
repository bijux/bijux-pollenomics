"""Conditional likelihood-release sensitivity on a finite common support."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Scenario:
    """One joint state with unchanged remainder weight and two likelihoods."""

    identity: str
    in_event: bool
    remainder_weight: Fraction
    old_likelihood: Fraction
    new_likelihood: Fraction


@dataclass(frozen=True, slots=True)
class OddsSensitivity:
    """Exact odds multiplier and its event-specific likelihood-ratio enclosure."""

    multiplier: Fraction
    lower: Fraction
    upper: Fraction


def release_odds_sensitivity(rows: tuple[Scenario, ...]) -> OddsSensitivity:
    """Compare finite conditional odds with a fixed positive remainder.

    Strictly positive likelihoods ensure identical represented support; changed
    support is refused rather than hidden in a finite ratio. The remainder
    includes a fixed prior and every unchanged model factor. These arithmetic
    bounds do not identify a calibrated source or historical posterior.
    """
    if not rows or any(
        not isinstance(row, Scenario)
        or not isinstance(row.identity, str)
        or not row.identity
        or row.identity != row.identity.strip()
        or type(row.in_event) is not bool
        or any(
            type(value) is not Fraction or value <= 0
            for value in (row.remainder_weight, row.old_likelihood, row.new_likelihood)
        )
        for row in rows
    ):
        raise ValueError(
            "owned scenarios with positive exact common-support weights required"
        )
    if len({row.identity for row in rows}) != len(rows):
        raise ValueError("scenario identities must be distinct")
    event = tuple(row for row in rows if row.in_event)
    complement = tuple(row for row in rows if not row.in_event)
    if not event or not complement:
        raise ValueError(
            "event and complement must both have positive represented support"
        )

    def mass(group: tuple[Scenario, ...], field: str) -> Fraction:
        return sum(
            (row.remainder_weight * getattr(row, field) for row in group), Fraction()
        )

    old_odds = mass(event, "old_likelihood") / mass(complement, "old_likelihood")
    new_odds = mass(event, "new_likelihood") / mass(complement, "new_likelihood")
    event_ratios = tuple(row.new_likelihood / row.old_likelihood for row in event)
    other_ratios = tuple(row.new_likelihood / row.old_likelihood for row in complement)
    return OddsSensitivity(
        new_odds / old_odds,
        min(event_ratios) / max(other_ratios),
        max(event_ratios) / min(other_ratios),
    )
