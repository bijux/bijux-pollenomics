"""Reconcile signed age claims to source-owned Swedish screen decisions."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from typing import Any

from .claims import classify_claim


def _index(
    rows: Sequence[Mapping[str, Any]], field: str
) -> dict[str, Mapping[str, Any]]:
    result: dict[str, Mapping[str, Any]] = {}
    for row in rows:
        identity = row.get(field)
        if not isinstance(identity, str) or not identity or identity in result:
            raise ValueError(f"Missing or duplicate source {field}")
        result[identity] = row
    return result


def review_signed_claims(
    samples: Sequence[Mapping[str, Any]],
    decisions: Sequence[Mapping[str, Any]],
    claims: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """Account for source claims and screen status without selecting a model.

    The caller must validate source and screen custody and obtain scoped source
    use authority before providing age values. This function checks owner
    correspondence within the supplied Swedish frame only.
    """
    source = _index(samples, "sample_id")
    screen = _index(decisions, "sample_id")
    swedish = {
        key: row for key, row in source.items() if row.get("country_code") == "SE"
    }
    selected = {
        key: row for key, row in screen.items() if row.get("country_code") == "SE"
    }
    if swedish.keys() != selected.keys():
        raise ValueError("Swedish source and screen sample rosters differ")
    owners = ("site_id", "collection_unit_id", "dataset_id", "country_code")
    site_statuses: dict[str, Counter[str]] = defaultdict(Counter)
    for identity, sample in swedish.items():
        if any(
            not isinstance(sample.get(field), str) or not sample[field]
            for field in owners
        ):
            raise ValueError("Source sample owner is unavailable")
        if any(sample.get(field) != selected[identity].get(field) for field in owners):
            raise ValueError("Screen owner differs from source sample")
        if (
            selected[identity].get("screen_status")
            not in {"necessary_candidate", "refused"}
            or selected[identity].get("lra_admission_status") != "refused"
        ):
            raise ValueError("Screen sample status is invalid")
        reasons = selected[identity].get("reason_codes")
        if (
            not isinstance(reasons, list)
            or any(not isinstance(reason, str) or not reason for reason in reasons)
            or (selected[identity]["screen_status"] == "refused") != bool(reasons)
            or type(selected[identity].get("count_candidate_observations")) is not int
            or selected[identity]["count_candidate_observations"] < 0
        ):
            raise ValueError("Screen sample reasons or count support are invalid")
        site_statuses[sample["site_id"]][selected[identity]["screen_status"]] += 1
    by_sample: dict[str, list[dict[str, Any]]] = defaultdict(list)
    claim_ids: set[str] = set()
    for claim in claims:
        subject_id = claim.get("subject_id")
        if claim.get("subject_type") != "sample":
            continue
        if not isinstance(subject_id, str) or subject_id not in swedish:
            if claim.get("country_code") == "SE":
                raise ValueError("Swedish age claim lacks its source sample")
            continue
        claim_id = claim.get("chronology_claim_id")
        if not isinstance(claim_id, str) or not claim_id or claim_id in claim_ids:
            raise ValueError("Missing or duplicate source claim identity")
        claim_ids.add(claim_id)
        sample = swedish[subject_id]
        if claim.get("subject_type") != "sample" or any(
            claim.get(field) != sample.get(field) for field in owners
        ):
            raise ValueError("Age claim owner differs from source sample")
        category = classify_claim(claim)
        if claim.get("refusal_reason") != "negative_bp":
            continue
        if category not in {
            "negative_source_point",
            "nonnegative_point_crossing_zero",
            "unresolved_source_interval",
        }:
            raise ValueError(
                "Negative refusal does not identify a signed point or bound"
            )
        by_sample[subject_id].append(
            {
                "claim_id": claim_id,
                "classification": category,
                "chronology_id": claim.get("chronology_id"),
                "point_bp": claim.get("source_age_value"),
                "younger_bp": claim.get("source_age_younger"),
                "older_bp": claim.get("source_age_older"),
            }
        )
    rows: list[dict[str, Any]] = []
    statuses: Counter[str] = Counter()
    for identity, sample_claims in sorted(by_sample.items()):
        sample = swedish[identity]
        categories = {claim["classification"] for claim in sample_claims}
        route = (
            "unresolved_source_interval"
            if "unresolved_source_interval" in categories
            else "negative_source_point"
            if "negative_source_point" in categories
            else "nonnegative_point_crossing_zero"
        )
        status = selected[identity]["screen_status"]
        statuses[f"{status}:{route}"] += 1
        site_counts = site_statuses[sample["site_id"]]
        site_loss = (
            "complete"
            if site_counts["refused"] and not site_counts["necessary_candidate"]
            else "partial"
            if site_counts["refused"]
            else "none"
        )
        rows.append(
            {
                "sample_id": identity,
                **{field: sample[field] for field in owners},
                "screen_status": status,
                "screen_reason_codes": sorted(selected[identity]["reason_codes"]),
                "site_loss": site_loss,
                "route": route,
                "claims": sorted(sample_claims, key=lambda row: row["claim_id"]),
            }
        )
    baseline = {
        identity
        for identity, decision in selected.items()
        if decision["screen_status"] == "necessary_candidate"
    }
    signed_leads = {
        row["sample_id"]
        for row in rows
        if row["screen_status"] == "refused" and row["route"] == "negative_source_point"
    }
    union = baseline | signed_leads
    lead_accounting = {
        "baseline_screen_samples": len(baseline),
        "baseline_screen_sites": len({swedish[key]["site_id"] for key in baseline}),
        "additional_refused_negative_point_leads": len(signed_leads),
        "additional_lead_sites": len({swedish[key]["site_id"] for key in signed_leads}),
        "conditional_union_samples": len(union),
        "conditional_union_sites": len({swedish[key]["site_id"] for key in union}),
        "scope": "source-point lead accounting only; no screen pass or scientific admission",
    }
    return {
        "assigned_swedish_samples": len(swedish),
        "assigned_swedish_sites": len({row["site_id"] for row in swedish.values()}),
        "sites_with_screen_candidates": sum(
            counts["necessary_candidate"] > 0 for counts in site_statuses.values()
        ),
        "screen_candidate_samples": sum(
            counts["necessary_candidate"] for counts in site_statuses.values()
        ),
        "screen_refused_samples": sum(
            counts["refused"] for counts in site_statuses.values()
        ),
        "unassigned_source_sites": "not_evaluated_by_assigned_country_filter",
        "negative_claim_rows": sum(len(values) for values in by_sample.values()),
        "sample_routes": dict(sorted(statuses.items())),
        "point_lead_accounting": lead_accounting,
        "samples": rows,
        "chronology_selected": False,
        "lra_admitted_samples": 0,
    }
