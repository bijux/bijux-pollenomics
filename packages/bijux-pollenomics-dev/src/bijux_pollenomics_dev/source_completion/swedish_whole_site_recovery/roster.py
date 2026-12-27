"""Select whole-site losses without merging native owners or inventing ages."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.client import positive_native_id


@dataclass(frozen=True)
class WholeSiteRoster:
    """Historical screen support, not a scientific or source-use decision."""

    samples: tuple[Mapping[str, Any], ...]
    partial_loss_samples: tuple[Mapping[str, Any], ...]
    candidate_samples: tuple[Mapping[str, Any], ...]
    sites_before: int
    samples_before: int
    sites_with_screen_candidates: int
    samples_with_screen_candidates: int


def _owner(value: object, prefix: str) -> str:
    if not isinstance(value, str) or not value.startswith(prefix):
        raise ValueError("Native owner identity is unavailable")
    number = positive_native_id(value[len(prefix) :], allow_decimal_text=True)
    if value != f"{prefix}{number}":
        raise ValueError("Native owner identity is not canonical")
    return value


def whole_site_roster(samples: Sequence[Mapping[str, Any]]) -> WholeSiteRoster:
    """Select all Swedish source sites with no retained-screen candidate.

    The caller must independently bind the input to its register and pinned
    source screen. These historical statuses are not current age selections.
    Every dataset and collection unit remains attached to its source owner.
    """
    sites: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    seen: set[str] = set()
    unit_owner: dict[str, str] = {}
    dataset_owner: dict[str, tuple[str, str]] = {}
    for row in samples:
        if row.get("country_code") != "SE":
            continue
        sample = _owner(row.get("sample_id"), "neotoma:sample:")
        site = _owner(row.get("site_id"), "neotoma:site:")
        unit = _owner(row.get("collection_unit_id"), "neotoma:collection-unit:")
        dataset = _owner(row.get("dataset_id"), "neotoma:dataset:")
        if sample in seen:
            raise ValueError("Registered sample identity is repeated")
        seen.add(sample)
        if unit in unit_owner and unit_owner[unit] != site:
            raise ValueError("Collection unit belongs to another source site")
        if dataset in dataset_owner and dataset_owner[dataset] != (site, unit):
            raise ValueError("Dataset belongs to another source unit")
        unit_owner[unit] = site
        dataset_owner[dataset] = (site, unit)
        if row.get("retained_screen_status") not in {"refused", "necessary_candidate"}:
            raise ValueError("Retained screen status is unavailable")
        sites[site].append(row)
    if not sites:
        raise ValueError("Swedish registered sample roster is empty")
    eligible = {
        site
        for site, rows in sites.items()
        if any(row["retained_screen_status"] == "necessary_candidate" for row in rows)
    }
    return WholeSiteRoster(
        samples=tuple(
            row
            for site in sorted(sites)
            if site not in eligible
            for row in sorted(sites[site], key=lambda item: item["sample_id"])
        ),
        partial_loss_samples=tuple(
            row
            for site in sorted(eligible)
            for row in sorted(sites[site], key=lambda item: item["sample_id"])
            if row["retained_screen_status"] == "refused"
        ),
        candidate_samples=tuple(
            row
            for site in sorted(eligible)
            for row in sorted(sites[site], key=lambda item: item["sample_id"])
            if row["retained_screen_status"] == "necessary_candidate"
        ),
        sites_before=len(sites),
        samples_before=len(seen),
        sites_with_screen_candidates=len(eligible),
        samples_with_screen_candidates=sum(
            row["retained_screen_status"] == "necessary_candidate"
            for rows in sites.values()
            for row in rows
        ),
    )
