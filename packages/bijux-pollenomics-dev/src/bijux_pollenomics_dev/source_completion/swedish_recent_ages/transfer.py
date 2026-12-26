"""Reconcile a frozen transfer cohort with signed source-point leads."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from hashlib import sha256
from typing import Any

from .claims import classify_claim
from .collection_dates import collection_year_relation


def transfer_comparison(
    samples: Sequence[Mapping[str, Any]],
    claims: Sequence[Mapping[str, Any]],
    units: Sequence[Mapping[str, Any]],
    models: Sequence[Mapping[str, Any]],
    targets: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """Replay locked source-default membership without approving the model.

    The caller must obtain scoped source-use authority before supplying ages.
    Signed leads retain date conflicts and missing dates; they are not added to
    the historical window or counted as LRA-admitted observations.
    """
    unit_by_id = {row["collection_unit_id"]: row for row in units}
    model_by_id = {row["chronology_id"]: row for row in models}
    if len(unit_by_id) != len(units) or len(model_by_id) != len(models):
        raise ValueError("Duplicate unit or chronology identity")
    claim_by_sample: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for claim in claims:
        if (
            claim.get("subject_type") == "sample"
            and claim.get("is_default_chronology") is True
        ):
            subject = claim.get("subject_id")
            if not isinstance(subject, str) or not subject:
                raise ValueError("A source-default age lacks its sample owner")
            claim_by_sample[subject].append(claim)
    site_results: list[dict[str, Any]] = []
    seen_sites: set[str] = set()
    for target in targets:
        site = target.get("site_id")
        unit_id, dataset_id = target.get("collection_unit_id"), target.get("dataset_id")
        if not isinstance(site, str) or not site or site in seen_sites:
            raise ValueError("Transfer site identity is missing or duplicated")
        seen_sites.add(site)
        source_samples = [
            row
            for row in samples
            if row.get("site_id") == site and row.get("country_code") == "SE"
        ]
        if (
            type(target.get("source_samples")) is not int
            or type(target.get("selected_samples")) is not int
            or target["source_samples"] < 0
            or target["selected_samples"] < 0
            or len({row.get("sample_id") for row in source_samples})
            != len(source_samples)
            or len(source_samples) != target.get("source_samples")
            or {row.get("collection_unit_id") for row in source_samples} != {unit_id}
            or {row.get("dataset_id") for row in source_samples} != {dataset_id}
        ):
            raise ValueError("Transfer source cohort differs from its frozen target")
        unit = unit_by_id.get(unit_id)
        if (
            not isinstance(unit, Mapping)
            or unit.get("site_id") != site
            or not isinstance(unit.get("source_payload"), dict)
            or type(unit.get("source_collection_unit_id")) is not int
            or type(unit["source_payload"].get("collectionunitid")) is not int
            or unit["source_payload"]["collectionunitid"]
            != unit["source_collection_unit_id"]
            or unit_id != f"neotoma:collection-unit:{unit['source_collection_unit_id']}"
        ):
            raise ValueError("Transfer collection-unit owner is unavailable")
        collection_date = unit["source_payload"].get("colldate")
        legacy: list[str] = []
        signed: list[dict[str, Any]] = []
        unresolved = 0
        for sample in source_samples:
            sid = sample.get("sample_id")
            if not isinstance(sid, str) or not sid:
                raise ValueError("Transfer sample identity is unavailable")
            matches: list[tuple[str, Mapping[str, Any]]] = []
            for claim in claim_by_sample[sid]:
                if claim.get("source_age_type") != "Calibrated radiocarbon years BP":
                    continue
                if any(
                    claim.get(key) != sample.get(key)
                    for key in (
                        "site_id",
                        "collection_unit_id",
                        "dataset_id",
                        "country_code",
                    )
                ):
                    raise ValueError("Transfer chronology claim owner differs")
                model = model_by_id.get(claim.get("chronology_id"))
                payload = (
                    model.get("source_payload") if isinstance(model, Mapping) else None
                )
                chronology = (
                    payload.get("chronology") if isinstance(payload, dict) else None
                )
                claim_payload = claim.get("source_payload")
                if (
                    not isinstance(model, Mapping)
                    or model.get("collection_unit_id") != unit_id
                    or model.get("site_id") != site
                    or model.get("source_is_default_assertion") is not True
                    or not isinstance(chronology, dict)
                    or chronology.get("isdefault") is not True
                    or not isinstance(payload, dict)
                    or type(payload.get("chronologyid")) is not int
                    or not isinstance(claim_payload, dict)
                    or type(claim_payload.get("chronologyid")) is not int
                    or claim_payload["chronologyid"] != payload["chronologyid"]
                    or model["chronology_id"]
                    != f"neotoma:chronology:{unit['source_collection_unit_id']}:{payload['chronologyid']}"
                ):
                    raise ValueError(
                        "Source-default chronology assertion is inconsistent"
                    )
                category = classify_claim(claim)
                if (
                    category == "nonnegative_source_point"
                    and claim.get("comparability_status") == "comparable"
                ):
                    matches.append(("legacy", claim))
                elif (
                    category == "negative_source_point"
                    and claim.get("refusal_reason") == "negative_bp"
                ):
                    matches.append(("signed", claim))
            if len(matches) > 1:
                raise ValueError("Multiple source-default point claims for one sample")
            if not matches:
                unresolved += 1
                continue
            kind, claim = matches[0]
            if kind == "legacy":
                legacy.append(sid)
            else:
                signed.append(
                    {
                        "sample_id": sid,
                        "chronology_id": claim["chronology_id"],
                        "claim_id": claim["chronology_claim_id"],
                        "point_bp": claim["source_age_value"],
                        "collection_year_relation": collection_year_relation(
                            claim["source_age_value"], collection_date
                        ),
                    }
                )
        if len(set(legacy)) != len(legacy):
            raise ValueError("Transfer legacy sample identity is duplicated")
        digest = sha256(("\n".join(sorted(legacy)) + "\n").encode()).hexdigest()
        if len(legacy) != target.get("selected_samples") or digest != target.get(
            "selected_sample_ids_sha256_newline_utf8"
        ):
            raise ValueError("Transfer legacy selected cohort differs")
        site_results.append(
            {
                "site_id": site,
                "source_samples": len(source_samples),
                "legacy_point_selected": len(legacy),
                "signed_source_point_leads": len(signed),
                "other_unresolved": unresolved,
                "collection_year_relations": dict(
                    sorted(
                        Counter(
                            item["collection_year_relation"]["relation"]
                            for item in signed
                        ).items()
                    )
                ),
                "signed_claims": sorted(signed, key=lambda row: row["sample_id"]),
            }
        )
    return {
        "sites": site_results,
        "chronology_selected": False,
        "scientific_admission": False,
        "rights": "unresolved_for_age_model_and_derivative_use",
    }
