"""Construct source-owned whole-site review records without selecting ages."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from decimal import Decimal, InvalidOperation
from hashlib import sha256
import json
import re
from typing import Any

from ..pollen_reconstruction.observed_profiles.profiles import sample_support
from ..swedish_source_use.purposes import OBSERVED_PROFILES
from .source import SourceReview
from .source_limits import nonunique_reported_control_depths, reviewed_depth_scope

_LABEL = re.compile(r"\b(?:cerealia|secale|triticum|hordeum|avena)\b", re.IGNORECASE)
_OWNER = ("site_id", "collection_unit_id", "dataset_id", "sample_id")


def reviewed_scope_digest(entries: Sequence[Mapping[str, Any]]) -> str:
    """Hash caller-reviewed owner/model/range tuples; this is not authentication."""
    rows = [
        {
            field: entry[field]
            for field in (
                "dataset_id",
                "site_id",
                "collection_unit_id",
                "source_model_scope",
            )
        }
        for entry in entries
        if entry.get("source_model_scope") is not None
    ]
    rows.sort(key=lambda row: row["dataset_id"])
    raw = json.dumps(
        rows, sort_keys=True, separators=(",", ":"), ensure_ascii=True
    ).encode("utf-8")
    return sha256(raw).hexdigest()


def _searches(
    roster: Sequence[Mapping[str, Any]],
    searches: Sequence[Mapping[str, Any]],
    expected_scope_sha256: str | None,
) -> dict[str, Mapping[str, Any]]:
    expected: dict[str, tuple[str, str]] = {}
    for row in roster:
        identity = (row["site_id"], row["collection_unit_id"])
        if row["dataset_id"] in expected and expected[row["dataset_id"]] != identity:
            raise ValueError("Dataset source owner differs within the review")
        expected[row["dataset_id"]] = identity
    result: dict[str, Mapping[str, Any]] = {}
    for entry in searches:
        dataset = entry.get("dataset_id")
        if not isinstance(dataset, str) or dataset in result:
            raise ValueError("Source-search dataset identity is absent or repeated")
        if (
            dataset not in expected
            or (entry.get("site_id"), entry.get("collection_unit_id"))
            != expected[dataset]
            or entry.get("external_core_binding") != "not_established"
            or entry.get("scientific_chronology_selection") != "not_supplied"
            or not isinstance(entry.get("search_review"), str)
            or not entry["search_review"].strip()
        ):
            raise ValueError(
                "Source-search evidence has an unsupported owner or decision"
            )
        url = entry.get("candidate_url")
        if url is not None and (
            not isinstance(url, str) or not url.startswith("https://")
        ):
            raise ValueError(
                "Source-search candidate must be an HTTPS URL or unavailable"
            )
        order = entry.get("review_order")
        if order is not None and (type(order) is not int or order < 0):
            raise ValueError("Source-search review order is invalid")
        scope = entry.get("source_model_scope")
        if scope is not None:
            if (
                not isinstance(scope, dict)
                or set(scope)
                != {"chronology_id", "note_sha256", "minimum", "maximum", "unit"}
                or type(scope.get("chronology_id")) is not int
                or scope["chronology_id"] <= 0
                or not isinstance(scope.get("note_sha256"), str)
                or re.fullmatch(r"[0-9a-f]{64}", scope["note_sha256"]) is None
                or scope.get("unit") != "cm"
                or not isinstance(scope.get("minimum"), str)
                or not isinstance(scope.get("maximum"), str)
            ):
                raise ValueError("Reviewed source-model scope is invalid")
            try:
                lower, upper = Decimal(scope["minimum"]), Decimal(scope["maximum"])
            except InvalidOperation as error:
                raise ValueError("Reviewed source-model range is invalid") from error
            if not lower.is_finite() or not upper.is_finite() or lower > upper:
                raise ValueError("Reviewed source-model range is invalid")
        result[dataset] = {
            "dataset_id": dataset,
            "review_order": order,
            "source_model_scope": scope,
            "site_id": entry["site_id"],
            "collection_unit_id": entry["collection_unit_id"],
            "candidate_url": url,
            "search_review": entry["search_review"],
            "external_core_binding": "not_established",
            "scientific_chronology_selection": "not_supplied",
            "external_source_use_status": "not_assessed",
            "acquisition_cost": "not_established",
            "search_scope": "finite public metadata search, not proof of absence",
        }
    orders = [
        entry["review_order"]
        for entry in result.values()
        if entry["review_order"] is not None
    ]
    if len(set(orders)) != len(orders):
        raise ValueError("Source-search review order is repeated")
    if expected_scope_sha256 is None:
        if any(entry["source_model_scope"] is not None for entry in result.values()):
            raise ValueError("Reviewed source-model scope requires a separate pin")
    elif (
        re.fullmatch(r"[0-9a-f]{64}", expected_scope_sha256) is None
        or reviewed_scope_digest(list(result.values())) != expected_scope_sha256
    ):
        raise ValueError("Reviewed source-model scope differs from its declared pin")
    if set(result) != set(expected):
        raise ValueError("Source-search outcomes do not cover the roster")
    return result


def _observations(
    rows: Sequence[Mapping[str, Any]], samples: Mapping[str, Mapping[str, Any]]
) -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = defaultdict(list)
    seen: set[str] = set()
    for row in rows:
        sample_id = row.get("sample_id")
        if not isinstance(sample_id, str):
            raise ValueError("Observation sample identity is unavailable")
        sample = samples.get(sample_id)
        if sample is None:
            continue
        if any(row.get(field) != sample.get(field) for field in _OWNER):
            raise ValueError("Observation source owner differs from its sample")
        identity = row.get("observation_id")
        if not isinstance(identity, str) or not identity or identity in seen:
            raise ValueError("Observation source identity is absent or repeated")
        seen.add(identity)
        status = row.get("source_use_status")
        if status not in {"permitted", "blocked"}:
            raise ValueError("Observation source-use status is unavailable")
        if status != sample.get("source_use_status"):
            raise ValueError("Observation and sample source-use statuses differ")
        if status == "blocked":
            if any(
                row.get(field) is not None
                for field in (
                    "source_reported_name",
                    "exact_numeric_value",
                    "source_element",
                )
            ):
                raise ValueError("Refused observation exposes source values")
            continue
        name = row.get("source_reported_name")
        if isinstance(name, str) and _LABEL.search(name):
            result[sample["sample_id"]].append(
                {
                    "observation_id": identity,
                    "source_label": name,
                    "source_element": row.get("source_element"),
                    "source_element_type": row.get("source_element_type"),
                    "source_unit": row.get("source_unit"),
                    "source_value": row.get("exact_numeric_value"),
                    "native_pollen_status": row.get("native_pollen_status"),
                    "source_locator": row.get("native_source_locator"),
                    "source_payload_sha256": row.get("native_payload_sha256"),
                    "source_variable_id": row.get("variable_id"),
                    "numeric_status": row.get("numeric_status"),
                }
            )
    return result


def build_records(
    review: SourceReview,
    searches: Sequence[Mapping[str, Any]],
    *,
    expected_scope_sha256: str | None = None,
) -> dict[str, Any]:
    """Reconcile source-scoped records; literal label matches are not taxonomy.

    The retained screen is historical. No input in this producer establishes a
    scientific chronology, implicit zero, original pollen sum or recovered age.
    """
    review.assert_unchanged()
    counts = review.counts
    if counts["source_use"]["purpose"] != OBSERVED_PROFILES:
        raise ValueError("Observed source use has a different purpose")
    roster = review.roster
    samples = {row["sample_id"]: row for row in roster.samples}
    if len(samples) != len(roster.samples):
        raise ValueError("Whole-site sample identities are repeated")
    search_by_dataset = _searches(roster.samples, searches, expected_scope_sha256)
    if set(review.chronologies) != set(search_by_dataset):
        raise ValueError("Chronology outcomes do not cover the roster")
    observations = _observations(counts["observations"], samples)
    site_rows: dict[str, dict[str, Any]] = {}
    sample_rows = []
    for sample in roster.samples:
        dataset = sample["dataset_id"]
        site = sample["site_id"]
        age = review.chronologies[dataset]
        status = age.get("status")
        if status not in {"permitted", "refused"}:
            raise ValueError("Chronology-use status is unavailable")
        count_status = sample.get("source_use_status")
        if count_status not in {"permitted", "blocked"}:
            raise ValueError("Count-use status is unavailable")
        permitted = dataset in counts["source_use"]["permitted"]
        if (count_status == "permitted") != permitted:
            raise ValueError("Sample and count authority dispositions differ")
        metadata = counts.get("profile_source_metadata", {}).get(dataset)
        metadata_allowed = dataset in counts["source_use"]["metadata_authorities"]
        if (metadata is not None) != metadata_allowed:
            raise ValueError("Metadata projection differs from its authority")
        metadata_status = "permitted" if metadata_allowed else "unavailable"
        if count_status == "blocked" and observations[sample["sample_id"]]:
            raise ValueError("Refused count source has label observations")
        name = None if metadata is None else metadata.get("site_name", {}).get("value")
        support = None
        claims: list[dict[str, Any]] | None = None
        if status == "permitted":
            sid = sample["sample_id"]
            native_sid = sid.removeprefix("neotoma:sample:")
            if sid not in age["samples"] or native_sid not in age["sample_support"]:
                raise ValueError("Authorized chronology omits a registered sample")
            support = age["sample_support"][native_sid]
            claims = age["samples"][sid]["claims"]
        elif any(key in age for key in ("samples", "sample_support", "chronologies")):
            raise ValueError("Refused chronology exposes source fields")
        count_support = sample_support(dict(sample))
        depth_scope = reviewed_depth_scope(
            age, count_support, search_by_dataset[dataset]["source_model_scope"]
        )
        sample_rows.append(
            {
                **{field: sample[field] for field in _OWNER},
                "count_use_status": count_status,
                "metadata_use_status": metadata_status,
                "chronology_use_status": status,
                "chronology_refusal_reason": age.get("reason"),
                "count_source_support": count_support,
                "reviewed_depth_scope": depth_scope,
                "chronology_source_support": support,
                "source_age_claims": claims,
                "source_label_matches": observations[sample["sample_id"]]
                if count_status == "permitted"
                else None,
                "source_label_match_count": len(observations[sample["sample_id"]])
                if count_status == "permitted"
                else None,
                "reporting_completeness": "not_established",
                "scientific_chronology_selection": "not_supplied",
                "recovery_disposition": "unresolved_calendar_support",
            }
        )
        if site not in site_rows:
            site_rows[site] = {
                "site_id": site,
                "source_site_names": set(),
                "datasets": set(),
                "units": set(),
                "sample_count": 0,
                "permitted_source_label_match_count": 0,
                "count_refused_samples": 0,
                "chronology_refused_samples": 0,
                "reviewed_depth_scope_counts": defaultdict(int),
            }
        current = site_rows[site]
        if isinstance(name, str) and name:
            current["source_site_names"].add(name)
        current["datasets"].add(dataset)
        current["units"].add(sample["collection_unit_id"])
        current["sample_count"] += 1
        current["permitted_source_label_match_count"] += len(
            observations[sample["sample_id"]]
        )
        current["count_refused_samples"] += count_status == "blocked"
        current["chronology_refused_samples"] += status == "refused"
        current["reviewed_depth_scope_counts"][depth_scope] += 1
    sites = []
    for _site, row in sorted(site_rows.items()):
        site_searches = [dict(search_by_dataset[d]) for d in sorted(row["datasets"])]
        # Search notes may contain restricted source names or identities.
        visible_searches = [
            s
            for s in site_searches
            if s["dataset_id"] in counts.get("profile_source_metadata", {})
        ]
        sites.append(
            {
                **row,
                "source_site_names": sorted(row["source_site_names"]),
                "datasets": sorted(row["datasets"]),
                "units": sorted(row["units"]),
                "source_label_match_count": (
                    None
                    if row["count_refused_samples"]
                    else row["permitted_source_label_match_count"]
                ),
                "source_search": visible_searches,
                "source_search_withheld": len(visible_searches) != len(site_searches),
                "reviewed_depth_scope_counts": dict(row["reviewed_depth_scope_counts"]),
                "source_nonunique_reported_control_depths": {
                    dataset: nonunique_reported_control_depths(
                        review.chronologies[dataset],
                        search_by_dataset[dataset]["source_model_scope"],
                    )
                    for dataset in sorted(row["datasets"])
                },
                "source_chronology_models": {
                    dataset: (
                        {
                            "status": "permitted",
                            "source_chronologies": review.chronologies[dataset][
                                "chronologies"
                            ],
                        }
                        if review.chronologies[dataset]["status"] == "permitted"
                        else {
                            "status": "refused",
                            "reason": review.chronologies[dataset]["reason"],
                        }
                    )
                    for dataset in sorted(row["datasets"])
                },
                "scientific_chronology_selection": "not_supplied",
                "recovery_dispositions": {
                    "newly_dated": 0,
                    "ambiguous_admissible_calendar_assignments": 0,
                    "unresolved_calendar_support": row["sample_count"],
                },
            }
        )
    sites.sort(
        key=lambda row: (
            min(
                (
                    search_by_dataset[dataset]["review_order"]
                    for dataset in row["datasets"]
                    if search_by_dataset[dataset]["review_order"] is not None
                ),
                default=10**9,
            ),
            row["site_id"],
        )
    )
    partition = {
        "candidates": sorted(row["sample_id"] for row in roster.candidate_samples),
        "whole_site_exclusions": sorted(samples),
        "partial_site_exclusions": sorted(
            row["sample_id"] for row in roster.partial_loss_samples
        ),
    }
    flattened = [identity for values in partition.values() for identity in values]
    if (
        len(flattened) != roster.samples_before
        or len(set(flattened)) != roster.samples_before
    ):
        raise ValueError("Screen populations do not partition native sample identities")
    review.assert_unchanged()
    return {
        "sites": sites,
        "samples": sample_rows,
        "screen_partition": partition,
        "screen_summary": {
            "sites_before": roster.sites_before,
            "samples_before": roster.samples_before,
            "candidate_sites": roster.sites_with_screen_candidates,
            "candidate_samples": roster.samples_with_screen_candidates,
            "whole_loss_sites": len(sites),
            "whole_loss_samples": len(partition["whole_site_exclusions"]),
            "partial_loss_sites": len(
                {row["site_id"] for row in roster.partial_loss_samples}
            ),
            "partial_loss_samples": len(partition["partial_site_exclusions"]),
            "new_scientific_decisions": 0,
            "newly_dated": 0,
            "ambiguous_admissible_calendar_assignments": 0,
            "unresolved_calendar_support": len(partition["whole_site_exclusions"]),
        },
        "scope": "private source review; no chronology selected, implicit zero, original denominator or scientific admission",
    }
