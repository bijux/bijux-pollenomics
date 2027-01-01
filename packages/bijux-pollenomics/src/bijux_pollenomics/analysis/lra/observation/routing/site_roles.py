"""Preserve independently supplied role decisions across a fixed site roster."""

from dataclasses import dataclass
from typing import Literal

Status = Literal["eligible", "denied", "unknown", "unattempted"]


@dataclass(frozen=True)
class Decision:
    """A role decision and the supplied evidence or refusal reason."""

    status: Status
    reason: str


@dataclass(frozen=True)
class SiteWindow:
    """Physical site-window identity and independent source/target decisions."""

    site: str
    window: str
    regional: Decision
    local: Decision
    observed: Decision
    context: Decision


@dataclass(frozen=True)
class RoutedSite:
    """One input site with candidate same-window external regional donors."""

    site_window: SiteWindow
    candidate_donor_sites: tuple[str, ...]
    local_readiness: Literal[
        "conditional", "no_qualified_donor", "denied", "unknown", "unattempted"
    ]


def route_sites(roster: tuple[SiteWindow, ...]) -> tuple[RoutedSite, ...]:
    """Retain all input rows and separate roles, excluding a target as its own donor.

    Input roles are externally qualified decisions. This function does not infer
    basin identity, scientific suitability, compatible time systems or draw folds.
    """
    if not isinstance(roster, tuple):
        raise ValueError("site roster must be a tuple")
    keys: set[tuple[str, str]] = set()
    for item in roster:
        if not isinstance(item, SiteWindow) or any(
            type(x) is not str or not x or x != x.strip()
            for x in (item.site, item.window)
        ):
            raise ValueError("canonical physical site and window identities required")
        key = (item.site, item.window)
        if key in keys:
            raise ValueError("duplicate physical site-window identity")
        keys.add(key)
        for decision in (item.regional, item.local, item.observed, item.context):
            if (
                not isinstance(decision, Decision)
                or decision.status
                not in ("eligible", "denied", "unknown", "unattempted")
                or type(decision.reason) is not str
                or not decision.reason.strip()
            ):
                raise ValueError("every role requires a status and reason")
    results: list[RoutedSite] = []
    for target in roster:
        donors = tuple(
            site.site
            for site in roster
            if site.window == target.window
            and site.site != target.site
            and site.regional.status == "eligible"
        )
        readiness: Literal[
            "conditional", "no_qualified_donor", "denied", "unknown", "unattempted"
        ]
        if target.local.status == "eligible":
            readiness = "conditional" if donors else "no_qualified_donor"
        else:
            readiness = target.local.status
        results.append(RoutedSite(target, donors, readiness))
    return tuple(results)
