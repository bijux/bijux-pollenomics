"""Preserve Neotoma country claims independently of geometric attribution."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from bijux_pollenomics.collection.spatial.country_classification.model import (
    RawCountryComparison,
)
from bijux_pollenomics.core.text import clean_optional_text

COUNTRY_NAMES_TO_CODES = {
    "Denmark": "DK",
    "Finland": "FI",
    "Norway": "NO",
    "Sweden": "SE",
}


@dataclass(frozen=True)
class CountryClaims:
    """Original source labels and the canonical countries they support."""

    raw: tuple[str, ...]
    recognized: tuple[str, ...]
    state: Literal["absent", "unrecognized", "unique", "conflicting"]

    def compare(self, derived_country: str | None) -> RawCountryComparison:
        """Compare explicit source claims with the separately derived country."""
        if self.state == "absent":
            return "not_supplied"
        if derived_country is None or self.state == "unrecognized":
            return "unresolved"
        if not any(
            country.casefold() == derived_country.casefold()
            for country in self.recognized
        ):
            return "conflicts"
        return "agrees" if self.state == "unique" else "unresolved"


def country_claims(
    site: Mapping[str, object],
    *,
    country_names: tuple[str, ...] = (),
    aliases: Mapping[str, str] | None = None,
) -> CountryClaims:
    """Resolve country tokens while retaining the native locality labels."""
    vocabulary = {name.casefold(): name for name in sorted(country_names)}
    for name, code in COUNTRY_NAMES_TO_CODES.items():
        vocabulary[name.casefold()] = name
        vocabulary[code.casefold()] = name
    for alias, country in (aliases or {}).items():
        normalized = vocabulary.get(country.strip().casefold())
        key = alias.strip().casefold()
        if key and normalized is not None:
            if key in vocabulary and vocabulary[key] != normalized:
                raise ValueError("Country alias conflicts with the country vocabulary")
            vocabulary[key] = normalized
    # Plain labels also contain administrative subdivisions. A structured
    # `country` field, unlike an untyped label, explicitly claims a country.
    values = site.get("geopolitical")
    if not isinstance(values, list):
        return CountryClaims((), (), "absent")
    raw: list[str] = []
    found: set[str] = set()
    explicit_unknown = False
    for value in values:
        explicit = isinstance(value, Mapping)
        candidate = (
            clean_optional_text(value.get("country"))
            if explicit
            else (clean_optional_text(value) if isinstance(value, str) else "")
        )
        if not candidate:
            continue
        raw.append(candidate)
        canonical = vocabulary.get(candidate.casefold())
        if canonical is not None:
            found.add(canonical)
        elif explicit:
            explicit_unknown = True
    recognized = tuple(sorted(found))
    state: Literal["absent", "unrecognized", "unique", "conflicting"]
    if len(recognized) > 1:
        state = "conflicting"
    elif explicit_unknown or (raw and not recognized):
        state = "unrecognized"
    elif recognized:
        state = "unique"
    else:
        state = "absent"
    return CountryClaims(tuple(raw), recognized, state)
