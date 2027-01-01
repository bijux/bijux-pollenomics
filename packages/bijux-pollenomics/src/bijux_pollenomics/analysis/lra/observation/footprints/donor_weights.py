"""Exact site and donor-group descriptive summaries on matched support."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class Site:
    """One physical site, exact change and a uniquely assigned donor group."""

    identity: str
    donors: tuple[str, ...]
    change: Fraction


def summaries(rows: tuple[Site, ...]) -> tuple[Fraction, Fraction, int, int]:
    """Return equal-site mean, equal-donor mean and their unit counts."""
    if not rows or any(not isinstance(row, Site) for row in rows):
        raise ValueError("nonempty site records required")
    unique: dict[str, Site] = {}
    for row in rows:
        if (
            not isinstance(row.identity, str)
            or not row.identity
            or row.identity != row.identity.strip()
            or type(row.change) is not Fraction
            or not isinstance(row.donors, tuple)
            or len(row.donors) != 1
            or any(
                not isinstance(d, str) or not d or d != d.strip() for d in row.donors
            )
        ):
            raise ValueError("site needs a canonical identity and one known donor")
        if row.identity in unique and unique[row.identity] != row:
            raise ValueError("conflicting records for one physical site")
        unique[row.identity] = row
    groups: dict[str, list[Fraction]] = {}
    for row in unique.values():
        groups.setdefault(row.donors[0], []).append(row.change)
    site_mean = sum((row.change for row in unique.values()), Fraction(0)) / len(unique)
    donor_mean = sum(
        (sum(values, Fraction(0)) / len(values) for values in groups.values()),
        Fraction(0),
    ) / len(groups)
    return site_mean, donor_mean, len(unique), len(groups)
