"""Finite site-direction bounds retaining unresolved paired support."""

from dataclasses import dataclass
from fractions import Fraction
from typing import Literal


@dataclass(frozen=True)
class Site:
    """A declared physical target and its mutually exclusive direction status."""

    identity: str
    status: Literal[
        "decline", "nondecline", "unresolved", "basin_unresolved", "ineligible"
    ]

    def __post_init__(self) -> None:
        if (
            not isinstance(self.identity, str)
            or not self.identity
            or self.identity != self.identity.strip()
            or self.status
            not in (
                "decline",
                "nondecline",
                "unresolved",
                "basin_unresolved",
                "ineligible",
            )
        ):
            raise ValueError("canonical site identity and known status required")


@dataclass(frozen=True)
class Bounds:
    """Exact eligible-site range and separately counted missing support."""

    eligible: int
    decline: int
    unresolved: int
    basin_unresolved: int
    ineligible: int
    lower: Fraction
    upper: Fraction


def declining_fraction(sites: tuple[Site, ...]) -> Bounds | None:
    """Bound the declining fraction without assigning a direction to missing sites.

    The caller must supply a complete, uniquely identified physical-site roster
    and qualify eligibility; this finite calculation cannot establish either.
    """
    if not isinstance(sites, tuple) or any(
        not isinstance(site, Site) for site in sites
    ):
        raise ValueError("a finite tuple of site decisions is required")
    if len({site.identity for site in sites}) != len(sites):
        raise ValueError("physical site identities must be unique")
    eligible = sum(site.status != "ineligible" for site in sites)
    if eligible == 0:
        return None
    d = sum(site.status == "decline" for site in sites)
    unresolved = sum(site.status == "unresolved" for site in sites)
    basin = sum(site.status == "basin_unresolved" for site in sites)
    ineligible = len(sites) - eligible
    return Bounds(
        eligible,
        d,
        unresolved,
        basin,
        ineligible,
        Fraction(d, eligible),
        Fraction(d + unresolved + basin, eligible),
    )
