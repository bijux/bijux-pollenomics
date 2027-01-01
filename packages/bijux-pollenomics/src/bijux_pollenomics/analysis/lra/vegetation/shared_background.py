"""Exact synthetic compatibility of receiver background intervals."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Receiver:
    """One distinct receiver and its admissible common-background interval."""

    identity: str
    lower: Fraction
    upper: Fraction


def shared_interval(
    receivers: tuple[Receiver, ...],
) -> tuple[Fraction, Fraction] | None:
    """Return the complete common interval or None for incompatible evidence."""
    if not receivers or any(
        not isinstance(r, Receiver)
        or not isinstance(r.identity, str)
        or not r.identity.strip()
        or r.identity != r.identity.strip()
        or type(r.lower) is not Fraction
        or type(r.upper) is not Fraction
        or not 0 <= r.lower <= r.upper <= 1
        for r in receivers
    ):
        raise ValueError("distinct identities and unit background intervals required")
    if len({r.identity for r in receivers}) != len(receivers):
        raise ValueError("receiver identities must be distinct")
    lower = max(r.lower for r in receivers)
    upper = min(r.upper for r in receivers)
    return (lower, upper) if lower <= upper else None


def enrichment_bounds(
    local: Fraction, interval: tuple[Fraction, Fraction]
) -> tuple[Fraction, Fraction]:
    """Bound local minus shared background over an admitted interval."""
    if (
        type(local) is not Fraction
        or not 0 <= local <= 1
        or not isinstance(interval, tuple)
        or len(interval) != 2
        or any(type(x) is not Fraction for x in interval)
        or not 0 <= interval[0] <= interval[1] <= 1
    ):
        raise ValueError("unit local cover and feasible background interval required")
    return local - interval[1], local - interval[0]


def minimum_displacement(
    reference: Fraction, receivers: tuple[Receiver, ...]
) -> tuple[Fraction, Fraction] | None:
    """Return an attaining background and distance, or None for conflict."""
    if type(reference) is not Fraction or not 0 <= reference <= 1:
        raise ValueError("a unit exact reference background is required")
    interval = shared_interval(receivers)
    if interval is None:
        return None
    witness = min(interval[1], max(interval[0], reference))
    return witness, abs(witness - reference)
