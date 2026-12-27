"""Account for demonstrated recovery over the maintained source-window design."""

from __future__ import annotations

from collections.abc import Mapping
from hashlib import sha256
import json
import re
from typing import Any

from bijux_pollenomics.collection.sources.landclim.published_inventory import reading

from ..pollen_reconstruction.national_execution import planning


def period_design() -> list[dict[str, Any]]:
    """Bind declared labels to the independent maintained published roster."""
    labels = planning.source_windows()
    if labels != reading._EXPECTED_WINDOWS or len(set(labels)) != len(labels):
        raise ValueError("Source-window design differs from its maintained roster")
    result = []
    for label in labels:
        match = re.fullmatch(r"(\d+)-(\d+) BP", label)
        if match is None:
            raise ValueError("Source-window label has unsupported bounds or units")
        younger, older = map(int, match.groups())
        if younger >= older:
            raise ValueError("Source-window bounds are invalid")
        result.append(
            {
                "period": label,
                "younger_bp": younger,
                "older_bp": older,
                "unit": "years BP",
                "boundary_convention": "source label; no assignment selected",
            }
        )
    return result


def period_design_digest() -> str:
    """Identify declared labels and parsed bounds, not source authenticity."""
    raw = json.dumps(period_design(), sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )
    return sha256(raw).hexdigest()


def period_gains(records: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Count demonstrated gains without assigning unresolved samples to periods."""
    sites = records.get("sites")
    samples = records.get("samples")
    if not isinstance(sites, list) or not isinstance(samples, list):
        raise ValueError("Recovery population is unavailable")
    site_ids = [site.get("site_id") for site in sites if isinstance(site, dict)]
    sample_ids = [
        sample.get("sample_id") for sample in samples if isinstance(sample, dict)
    ]
    if (
        not sites
        or not samples
        or len(site_ids) != len(sites)
        or any(not isinstance(x, str) or not x for x in site_ids)
        or len(set(site_ids)) != len(site_ids)
        or len(sample_ids) != len(samples)
        or any(not isinstance(x, str) or not x for x in sample_ids)
        or len(set(sample_ids)) != len(sample_ids)
    ):
        raise ValueError("Recovery period population identities are invalid")
    site_set = set(site_ids)
    observed_sites: set[str] = set()
    refused_sites: set[str] = set()
    refused_levels = 0
    for sample in samples:
        site = sample.get("site_id")
        status = sample.get("chronology_use_status")
        if (
            not isinstance(site, str)
            or site not in site_set
            or sample.get("scientific_chronology_selection") != "not_supplied"
            or sample.get("recovery_disposition") != "unresolved_calendar_support"
            or status not in {"permitted", "refused"}
        ):
            raise ValueError("Recovery period support is not unresolved")
        observed_sites.add(site)
        if status == "refused":
            if (
                sample.get("source_age_claims") is not None
                or sample.get("chronology_source_support") is not None
            ):
                raise ValueError("Refused chronology exposes source fields")
            refused_sites.add(site)
            refused_levels += 1
    if observed_sites != site_set:
        raise ValueError("Recovery period site has no sample support")
    return [
        {
            **period,
            "newly_moved_sites": 0,
            "newly_dated_levels": 0,
            "unresolved_sites": len(sites),
            "sites_with_any_chronology_refusal": len(refused_sites),
            "sites_without_chronology_refusal": len(sites) - len(refused_sites),
            "unresolved_levels": len(samples),
            "levels_with_chronology_refusal": refused_levels,
            "levels_without_chronology_refusal": len(samples) - refused_levels,
            "interpretation": "no new review gain; historical and future coverage remain unknown",
        }
        for period in period_design()
    ]
