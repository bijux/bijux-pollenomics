"""Decompose a paired local contrast using its actual donor background."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Support:
    """Caller-qualified physical, temporal and taxonomic comparison identity."""

    target: str
    period: str
    taxon: str
    footprint: str
    scenario: str
    unit: str


@dataclass(frozen=True, slots=True)
class Background:
    """One independently calculated background on declared common support."""

    identity: str
    support: Support
    value: Fraction


@dataclass(frozen=True, slots=True)
class Local:
    """A signed local estimate bound to the background used to compute it."""

    background_id: str
    support: Support
    value: Fraction


def decompose(
    local: Local, excluded: Background | None, full: Background
) -> tuple[Fraction, Fraction, Fraction] | None:
    """Return local−excluded, excluded−full, local−full; preserve missing support.

    Equal support labels are necessary but do not qualify the inputs' scientific
    provenance. An absent excluded donor pool leaves the correction unavailable.
    """
    if not isinstance(local, Local) or not isinstance(full, Background):
        raise ValueError("local estimate and full background required")
    values = (
        (
            local.background_id,
            full.identity,
            *(
                getattr(local.support, key)
                for key in (
                    "target",
                    "period",
                    "taxon",
                    "footprint",
                    "scenario",
                    "unit",
                )
            ),
        )
        if isinstance(local.support, Support)
        else ()
    )
    if (
        not values
        or any(
            not isinstance(x, str) or not x.strip() or x != x.strip() for x in values
        )
        or type(local.value) is not Fraction
        or type(full.value) is not Fraction
        or local.support != full.support
    ):
        raise ValueError("complete matching support and exact values required")
    if excluded is None:
        return None
    if (
        not isinstance(excluded, Background)
        or not isinstance(excluded.identity, str)
        or not excluded.identity.strip()
        or excluded.identity != excluded.identity.strip()
        or type(excluded.value) is not Fraction
        or excluded.support != local.support
        or excluded.identity != local.background_id
        or excluded.identity == full.identity
    ):
        raise ValueError("the local estimate must use the distinct excluded background")
    first = local.value - excluded.value
    second = excluded.value - full.value
    return first, second, local.value - full.value
