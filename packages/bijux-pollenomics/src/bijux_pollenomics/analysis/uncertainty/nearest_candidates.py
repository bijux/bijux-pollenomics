"""Nearest candidates under an independent box of distance intervals."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class DistanceBound:
    """One distinct candidate and its nonnegative closed distance interval."""

    identity: str
    lower: Fraction
    upper: Fraction


@dataclass(frozen=True, slots=True)
class NearestCandidates:
    """Possible minimizers and the candidate uniquely nearest in every completion."""

    possible: tuple[str, ...]
    always_unique: str | None


def nearest_candidates(bounds: tuple[DistanceBound, ...]) -> NearestCandidates:
    """Return exact candidate sets under independently selectable distances.

    A candidate can tie for the minimum iff its lower endpoint is at most
    every other upper endpoint. It is uniquely minimal for every completion iff
    its upper endpoint is strictly below every other lower endpoint. Equality
    permits a tie. The box is an explicit relaxation of shared location error;
    it does not establish physical positions or justify transferring a core.
    """
    if not bounds:
        raise ValueError("At least one distance bound is required")
    if any(
        not isinstance(item, DistanceBound)
        or not isinstance(item.identity, str)
        or not item.identity
        or item.identity != item.identity.strip()
        or type(item.lower) is not Fraction
        or type(item.upper) is not Fraction
        or not 0 <= item.lower <= item.upper
        for item in bounds
    ):
        raise ValueError(
            "Candidates require distinct identities and exact distance bounds"
        )
    if len({item.identity for item in bounds}) != len(bounds):
        raise ValueError("Candidate identities must be distinct")
    possible = tuple(
        sorted(
            item.identity
            for item in bounds
            if all(item.lower <= rival.upper for rival in bounds if rival is not item)
        )
    )
    unique = tuple(
        item.identity
        for item in bounds
        if all(item.upper < rival.lower for rival in bounds if rival is not item)
    )
    return NearestCandidates(possible, unique[0] if unique else None)
