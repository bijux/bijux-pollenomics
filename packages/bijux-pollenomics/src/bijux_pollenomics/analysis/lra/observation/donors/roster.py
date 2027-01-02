"""Disposition of one declared finite regional donor candidate roster."""

from collections.abc import Iterable
from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Donor:
    """Source, independently qualified physical identity, distance and eligibility."""

    source: str
    physical: str | None
    distance: Fraction
    eligible: bool | None


def dispositions(
    donors: Iterable[Donor], target: str, max_distance: Fraction, cap: int
) -> tuple[tuple[str, str], ...]:
    """Return one disposition per supplied source, using stable distance ties."""
    donors = tuple(donors)
    if (
        not isinstance(target, str)
        or not target.strip()
        or target != target.strip()
        or type(max_distance) is not Fraction
        or max_distance < 0
        or type(cap) is not int
        or cap < 0
    ):
        raise ValueError("a target, nonnegative exact extent and cap are required")
    if any(
        not isinstance(d, Donor)
        or not isinstance(d.source, str)
        or not d.source.strip()
        or d.source != d.source.strip()
        or (
            d.physical is not None
            and (
                not isinstance(d.physical, str)
                or not d.physical.strip()
                or d.physical != d.physical.strip()
            )
        )
        or type(d.distance) is not Fraction
        or d.distance < 0
        or (d.eligible is not None and type(d.eligible) is not bool)
        for d in donors
    ):
        raise ValueError(
            "source identity, distance and qualified statuses are required"
        )
    if len({d.source for d in donors}) != len(donors):
        raise ValueError("candidate source identities must be distinct")
    outcomes: dict[str, str] = {}
    admitted = []
    for d in donors:
        if d.physical == target:
            outcomes[d.source] = "target-alias"
        elif d.distance > max_distance:
            outcomes[d.source] = "outside-extent"
        elif d.physical is None or d.eligible is None:
            outcomes[d.source] = "unresolved"
        elif not d.eligible:
            outcomes[d.source] = "ineligible"
        else:
            admitted.append(d)
    admitted.sort(key=lambda d: (d.distance, d.source))
    physical_seen: set[str] = set()
    eligible_unique = []
    for donor in admitted:
        if donor.physical is None:
            raise AssertionError("admitted donor must have a physical identity")
        if donor.physical in physical_seen:
            outcomes[donor.source] = "duplicate-physical"
        else:
            physical_seen.add(donor.physical)
            eligible_unique.append(donor)
    for i, donor in enumerate(eligible_unique):
        outcomes[donor.source] = "selected" if i < cap else "cap-excluded"
    return tuple(sorted(outcomes.items()))
