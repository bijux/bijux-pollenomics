"""Reconcile recorded age-claim ownership without choosing a chronology."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from .model import SwedishSourceRegister


def verify_age_claims(
    register: SwedishSourceRegister, claims: list[dict[str, Any]]
) -> None:
    """Check every selected claim and the screen's exact comparable-claim lists."""
    sites = {row["site_id"]: row for row in register.sites}
    units = {row["collection_unit_id"] for row in register.units}
    datasets = {row["dataset_id"] for row in register.datasets}
    samples = {row["sample_id"]: row for row in register.samples}
    comparable: dict[str, set[str]] = defaultdict(set)
    seen: set[str] = set()
    for claim in claims:
        subject = claim.get("subject_id")
        if not (
            subject in samples
            or claim.get("site_id") in sites
            or claim.get("collection_unit_id") in units
            or claim.get("dataset_id") in datasets
        ):
            continue
        claim_id = claim.get("chronology_claim_id")
        if not isinstance(claim_id, str) or not claim_id or claim_id in seen:
            raise ValueError("Age claim identity is missing or duplicated")
        seen.add(claim_id)
        if (
            claim.get("subject_type") != "sample"
            or not isinstance(subject, str)
            or subject not in samples
        ):
            raise ValueError("Age claim references a missing selected sample")
        sample = samples[subject]
        if any(
            claim.get(key) != sample[key]
            for key in ("site_id", "collection_unit_id", "dataset_id")
        ):
            raise ValueError("Age claim owner differs from its sample")
        if claim.get("country_code") != sites[sample["site_id"]]["country_code"]:
            raise ValueError("Age claim country differs from its sample")
        if claim.get("comparability_status") == "comparable":
            comparable[subject].add(claim_id)
    for sample_id, sample in samples.items():
        declared = sample["owned_comparable_age_claim_ids"]
        if not isinstance(declared, list) or any(
            not isinstance(value, str) or not value for value in declared
        ):
            raise ValueError("Screen comparable-claim identities are invalid")
        if (
            len(set(declared)) != len(declared)
            or set(declared) != comparable[sample_id]
        ):
            raise ValueError("Screen comparable claims differ from sample-owned claims")
