"""Reconcile source-screen sample routes and site-level chronology losses."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Any

from bijux_pollenomics.analysis.lra.materialization.models import canonical_bytes

from .routes import classify_refused_sample


@dataclass(frozen=True)
class ChronologyRecoveryReview:
    """Preliminary source-screen review, without chronology selection or admission."""

    samples: tuple[dict[str, Any], ...]
    sites: tuple[dict[str, Any], ...]
    summary: dict[str, Any]


def _index(rows: list[dict[str, Any]], key: str) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for row in rows:
        value = row.get(key)
        if not isinstance(value, str) or not value or value in result:
            raise ValueError(f"Source {key} is missing or duplicated")
        result[value] = row
    return result


def review_chronology_gaps(
    samples: list[dict[str, Any]],
    decisions: list[dict[str, Any]],
    claims: list[dict[str, Any]],
) -> ChronologyRecoveryReview:
    """Reconcile assigned Swedish sample IDs before deriving recovery leads.

    An age route describes a screen refusal, not a recovered sample. Other
    sample refusals remain visible separately; claim refusals on candidates
    remain claim-level evidence and do not change their screen status.
    """
    source = _index(samples, "sample_id")
    screen = _index(decisions, "sample_id")
    swedish_source = {k: v for k, v in source.items() if v.get("country_code") == "SE"}
    swedish_screen = {k: v for k, v in screen.items() if v.get("country_code") == "SE"}
    if swedish_source.keys() != swedish_screen.keys():
        raise ValueError("Swedish source and screen sample rosters differ")
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    seen_claims: set[str] = set()
    for claim in claims:
        sample_id = claim.get("subject_id")
        if not isinstance(sample_id, str) or sample_id not in swedish_source:
            continue
        identifier = claim.get("chronology_claim_id")
        if (
            not isinstance(identifier, str)
            or not identifier
            or identifier in seen_claims
        ):
            raise ValueError("Swedish age claim identity is missing or duplicated")
        seen_claims.add(identifier)
        sample = swedish_source[sample_id]
        if claim.get("subject_type") != "sample" or any(
            claim.get(field) != sample.get(field)
            for field in ("site_id", "collection_unit_id", "dataset_id", "country_code")
        ):
            raise ValueError("Swedish age claim owner differs from its sample")
        grouped[sample_id].append(claim)
    site_counts: dict[str, Counter[str]] = defaultdict(Counter)
    route_counts: Counter[str] = Counter()
    output = []
    candidate_negative_claims = 0
    candidate_negative_samples = 0
    refused_negative_claims = 0
    refused_negative_samples = 0
    comparable_claim_counts: Counter[str] = Counter()
    for sample_id, sample in sorted(swedish_source.items()):
        decision = swedish_screen[sample_id]
        if any(
            decision.get(field) != sample.get(field)
            for field in ("site_id", "collection_unit_id", "dataset_id", "country_code")
        ):
            raise ValueError("Screen sample owner differs from source")
        site_id = sample.get("site_id")
        payload = sample.get("source_payload")
        if not isinstance(site_id, str) or not site_id or not isinstance(payload, dict):
            raise ValueError("Sample source identity or payload is missing")
        if (
            "depth" not in payload
            or "source_depth" not in sample
            or canonical_bytes(payload["depth"])
            != canonical_bytes(sample["source_depth"])
        ):
            raise ValueError("Sample depth differs from native source payload")
        status = decision.get("screen_status")
        reasons = decision.get("reason_codes")
        if (
            not isinstance(status, str)
            or status not in {"necessary_candidate", "refused"}
            or not isinstance(reasons, list)
            or any(not isinstance(reason, str) or not reason for reason in reasons)
        ):
            raise ValueError("Sample screen decision is invalid")
        if (status == "refused") != bool(reasons):
            raise ValueError("Sample screen status and reasons disagree")
        site_counts[site_id][status] += 1
        sample_claims = grouped[sample_id]
        comparable = sorted(
            row["chronology_claim_id"]
            for row in sample_claims
            if row.get("comparability_status") == "comparable"
        )
        comparable_claim_counts[str(len(comparable))] += 1
        if comparable:
            site_counts[site_id]["comparable_age_samples"] += 1
        if len(comparable) > 1:
            site_counts[site_id]["multiple_comparable_claim_samples"] += 1
        declared = decision.get("owned_comparable_age_claim_ids")
        if (
            not isinstance(declared, list)
            or any(not isinstance(item, str) or not item for item in declared)
            or sorted(declared) != comparable
        ):
            raise ValueError("Screen comparable claim identities differ from source")
        count = decision.get("count_candidate_observations")
        if type(count) is not int or count < 0:
            raise ValueError("Screen count candidate support is invalid")
        negatives = [
            row for row in sample_claims if row.get("refusal_reason") == "negative_bp"
        ]
        if status == "necessary_candidate" and negatives:
            candidate_negative_samples += 1
            candidate_negative_claims += len(negatives)
        if status == "refused" and negatives:
            refused_negative_samples += 1
            refused_negative_claims += len(negatives)
        if status != "refused":
            continue
        if "no_sample_owned_comparable_typed_age" in reasons:
            route = classify_refused_sample(sample_id, sample_claims)
            route_name = route.route
            claim_ids = list(route.claim_ids)
            claim_reasons = list(route.secondary_reasons)
            route_counts[route_name] += 1
        else:
            route_name = "not_an_age_refusal"
            claim_ids = sorted(row["chronology_claim_id"] for row in sample_claims)
            claim_reasons = sorted(
                {
                    row["refusal_reason"]
                    for row in sample_claims
                    if isinstance(row.get("refusal_reason"), str)
                    and row["refusal_reason"]
                }
            )
        output.append(
            {
                "sample_id": sample_id,
                "site_id": site_id,
                "collection_unit_id": sample["collection_unit_id"],
                "dataset_id": sample["dataset_id"],
                "source_depth": sample["source_depth"],
                "depth_unit": "not_asserted",
                "age_route": route_name,
                "age_claim_ids": claim_ids,
                "age_refusal_reasons": claim_reasons,
                "screen_refusal_reasons": sorted(reasons),
                "count_candidate_observations": count,
            }
        )
    sites = []
    loss_counts: Counter[str] = Counter()
    for site_id, counts in sorted(site_counts.items()):
        candidate, refused = counts["necessary_candidate"], counts["refused"]
        loss = (
            "complete"
            if refused and not candidate
            else "partial"
            if refused
            else "none"
        )
        loss_counts[loss] += 1
        sites.append(
            {
                "site_id": site_id,
                "screen_candidates": candidate,
                "screen_refused": refused,
                "screen_total": candidate + refused,
                "site_loss": loss,
                "comparable_age_samples": counts["comparable_age_samples"],
                "multiple_comparable_claim_samples": counts[
                    "multiple_comparable_claim_samples"
                ],
            }
        )
    return ChronologyRecoveryReview(
        tuple(output),
        tuple(sites),
        {
            "samples_before_screen": len(swedish_source),
            "sites_before_screen": len(sites),
            "samples_with_comparable_source_age": sum(
                count
                for number, count in comparable_claim_counts.items()
                if number != "0"
            ),
            "samples_without_comparable_source_age": comparable_claim_counts["0"],
            "sites_with_comparable_source_age": sum(
                counts["comparable_age_samples"] > 0 for counts in site_counts.values()
            ),
            "sites_without_comparable_source_age": sum(
                counts["comparable_age_samples"] == 0 for counts in site_counts.values()
            ),
            "sites_with_multiple_comparable_claims": sum(
                counts["multiple_comparable_claim_samples"] > 0
                for counts in site_counts.values()
            ),
            "samples_screen_candidates": sum(
                c["necessary_candidate"] for c in site_counts.values()
            ),
            "samples_screen_refused": sum(c["refused"] for c in site_counts.values()),
            "age_route_counts": dict(sorted(route_counts.items())),
            "site_loss_counts": dict(sorted(loss_counts.items())),
            "comparable_claim_counts": dict(sorted(comparable_claim_counts.items())),
            "candidate_samples_with_negative_alternatives": candidate_negative_samples,
            "candidate_negative_claim_rows": candidate_negative_claims,
            "refused_samples_with_negative_claims": refused_negative_samples,
            "refused_negative_claim_rows": refused_negative_claims,
        },
    )
