"""Audit source age model ownership without admitting an LRA chronology."""

from collections import Counter, defaultdict

from ..chronology import chronology_model_status
from ..reading import NeotomaEvidence
from .accounting import source_accounting
from .pollen_screen import assess_neotoma_pollen_screen


def audit_chronology_ownership(evidence: NeotomaEvidence) -> dict[str, object]:
    """Partition screen leads by retained model identity and ownership.

    An unavailable model is unresolved. Neither a matching model nor a
    comparable age establishes a reconstruction-ready chronology.
    """
    screen = assess_neotoma_pollen_screen(evidence)
    accounting = source_accounting(evidence, None)
    partitions: dict[str, Counter[str]] = defaultdict(Counter)
    for decision in screen.as_dict()["sample_decisions"]:
        sample_id = decision["sample_id"]
        sample = accounting.indexes["samples"][sample_id].payload()
        if sample["country_code"] not in {"SE", "UNASSIGNED"}:
            continue
        statuses = {
            chronology_model_status(
                sample,
                accounting.indexes["age_claims"][claim_id].payload(),
                accounting.indexes["chronologies"],
            )
            for claim_id in decision["owned_comparable_age_claim_ids"]
        }
        if statuses - {"matching_retained_model", "model_unavailable"}:
            raise ValueError("Comparable source age has conflicting model ownership")
        if not statuses:
            partition = "no_owned_comparable_age"
        elif statuses == {"matching_retained_model"}:
            partition = "matching_retained_model_only"
        elif "matching_retained_model" in statuses:
            partition = "matching_and_unresolved_models"
        else:
            partition = "model_unresolved"
        partitions[str(sample["country_code"])][partition] += 1
    evidence.assert_unchanged()
    return {
        "source_snapshot_id": evidence.manifest()["source_snapshot_id"],
        "screen_digest": screen.result_digest,
        "countries": {
            country: dict(sorted(counts.items()))
            for country, counts in sorted(partitions.items())
        },
        "lra_age_status": "not_admitted",
    }
