"""Exact decomposition of a mean over common site support."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Site:
    """One named common-support site's two values and normalized weights."""

    identity: str
    before: Fraction
    after: Fraction
    weight_before: Fraction
    weight_after: Fraction


def decompose(sites: tuple[Site, ...]) -> tuple[Fraction, Fraction, Fraction, Fraction]:
    """Return old mean, new mean, value change and later-value weight effect."""
    if not sites or any(
        not isinstance(s, Site)
        or not isinstance(s.identity, str)
        or not s.identity.strip()
        or s.identity != s.identity.strip()
        or any(
            type(x) is not Fraction or not 0 <= x <= 1
            for x in (s.before, s.after, s.weight_before, s.weight_after)
        )
        for s in sites
    ):
        raise ValueError("complete named unit values and weights are required")
    if len({s.identity for s in sites}) != len(sites):
        raise ValueError("site identities must be distinct")
    if (
        sum((s.weight_before for s in sites), Fraction()) != 1
        or sum((s.weight_after for s in sites), Fraction()) != 1
    ):
        raise ValueError("both period weight vectors must sum to one")
    before = sum((s.weight_before * s.before for s in sites), Fraction())
    after = sum((s.weight_after * s.after for s in sites), Fraction())
    value_effect = sum(
        (s.weight_before * (s.after - s.before) for s in sites), Fraction()
    )
    weight_effect = sum(
        ((s.weight_after - s.weight_before) * s.after for s in sites), Fraction()
    )
    return before, after, value_effect, weight_effect
