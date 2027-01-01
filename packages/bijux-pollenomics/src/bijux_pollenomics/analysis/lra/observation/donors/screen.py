"""Finite donor spatial screens without asserting scientific eligibility."""

from dataclasses import dataclass
from fractions import Fraction
from typing import Literal


@dataclass(frozen=True)
class Candidate:
    """One named offset in kilometres and independently assessed support."""

    identity: str
    east_km: Fraction
    north_km: Fraction
    qualified: bool | None


def screen(
    candidates: tuple[Candidate, ...], geometry: Literal["square", "circle"]
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Return eligible and unresolved source identities within the stated extent."""
    if geometry not in ("square", "circle"):
        raise ValueError("unknown spatial extent")
    if not isinstance(candidates, tuple):
        raise ValueError("a retained candidate tuple is required")
    if any(
        not isinstance(c, Candidate)
        or not isinstance(c.identity, str)
        or not c.identity
        or c.identity != c.identity.strip()
        or not isinstance(c.east_km, Fraction)
        or not isinstance(c.north_km, Fraction)
        or (c.qualified is not None and type(c.qualified) is not bool)
        for c in candidates
    ):
        raise ValueError(
            "canonical identities, exact offsets and explicit qualification required"
        )
    if len({c.identity for c in candidates}) != len(candidates):
        raise ValueError("candidate identities must be distinct")
    eligible = []
    unresolved = []
    for c in candidates:
        inside = (
            (abs(c.east_km) <= 50 and abs(c.north_km) <= 50)
            if geometry == "square"
            else c.east_km**2 + c.north_km**2 <= 100**2
        )
        if inside and c.qualified is True:
            eligible.append(c.identity)
        elif inside and c.qualified is None:
            unresolved.append(c.identity)
    return tuple(sorted(eligible)), tuple(sorted(unresolved))
