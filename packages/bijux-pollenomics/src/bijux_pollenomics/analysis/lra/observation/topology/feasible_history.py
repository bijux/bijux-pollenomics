"""Exact cover witnesses for finite topology-specific response histories."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class History:
    """A source-owned topology option with a bounded scalar response model."""

    identity: str
    modern_record: str
    gain: Fraction
    cover_low: Fraction
    cover_high: Fraction


def feasible(
    histories: tuple[History, ...], modern_record: str, observed: Fraction
) -> tuple[tuple[str, Fraction], ...]:
    """Return all topology-specific cover witnesses in the declared family."""
    if (
        not histories
        or not isinstance(modern_record, str)
        or not modern_record
        or modern_record != modern_record.strip()
        or not isinstance(observed, Fraction)
        or not 0 <= observed <= 1
    ):
        raise ValueError(
            "a nonempty family, canonical modern record and unit observation are required"
        )
    if any(
        not isinstance(h, History)
        or not isinstance(h.identity, str)
        or not h.identity
        or h.identity != h.identity.strip()
        or not isinstance(h.modern_record, str)
        or not h.modern_record
        or h.modern_record != h.modern_record.strip()
        or any(not isinstance(v, Fraction) for v in (h.gain, h.cover_low, h.cover_high))
        or h.gain <= 0
        or not 0 <= h.cover_low <= h.cover_high <= 1
        or h.gain * h.cover_high > 1
        for h in histories
    ):
        raise ValueError("topology responses require named unit-range positive models")
    if len({h.identity for h in histories}) != len(histories):
        raise ValueError("topology identities must be distinct")
    matching = tuple(h for h in histories if h.modern_record == modern_record)
    if not matching:
        raise ValueError("no topology support for the modern record")
    return tuple(
        (h.identity, observed / h.gain)
        for h in matching
        if h.cover_low <= observed / h.gain <= h.cover_high
    )
