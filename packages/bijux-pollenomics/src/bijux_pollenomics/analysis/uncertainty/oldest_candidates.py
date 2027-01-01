"""Oldest possible sample identities under independent closed BP intervals."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DatedSample:
    """A sample owner and its inclusive integer BP age bounds."""

    identity: str
    younger: int
    older: int


@dataclass(frozen=True, slots=True)
class OldestCandidates:
    """Attainable maximum range and the possible and always-unique owners."""

    maximum_range: tuple[int, int]
    possible: tuple[str, ...]
    always_unique: str | None


def oldest_candidates(samples: tuple[DatedSample, ...]) -> OldestCandidates:
    """Compute exact extrema for independently selectable integer BP ages.

    Unknown and undated samples must be accounted for separately, not encoded
    as zero. This conditional calculation does not establish source ownership,
    an age distribution, biological arrival or domestication.
    """
    if not samples or any(
        not isinstance(row, DatedSample)
        or not isinstance(row.identity, str)
        or not row.identity
        or row.identity != row.identity.strip()
        or type(row.younger) is not int
        or type(row.older) is not int
        or not 0 <= row.younger <= row.older
        for row in samples
    ):
        raise ValueError(
            "owned samples with closed nonnegative integer BP bounds required"
        )
    if len({row.identity for row in samples}) != len(samples):
        raise ValueError("sample identities must be distinct")
    maximum = (max(row.younger for row in samples), max(row.older for row in samples))
    possible = tuple(sorted(row.identity for row in samples if row.older >= maximum[0]))
    unique = tuple(
        row.identity
        for row in samples
        if all(row.younger > other.older for other in samples if other is not row)
    )
    return OldestCandidates(maximum, possible, unique[0] if unique else None)
