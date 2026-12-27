"""Conserve the register while keeping reporting and identification orthogonal."""

from __future__ import annotations

from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics.core.filesystem import read_regular_file

from ...swedish_source_use.purposes import CEREAL_OBSERVABILITY
from .reporting import reporting_state

REVIEW_SHA256 = "5727ed9f735436aa6c806368be0bf1f39402c4f84575cb94562e8c879b6bb057"
UNMATCHED_IDS = frozenset({1947, 427, 416, 2941, 49802})


def read_review_vocabulary(
    path: Path, snapshot: str
) -> tuple[list[dict[str, Any]], bytes]:
    """Pin the historical query roster; admit no scientific taxonomy from it."""
    raw = read_regular_file(path, max_bytes=8 * 1024 * 1024)
    if sha256(raw).hexdigest() != REVIEW_SHA256:
        raise ValueError(
            "Historical candidate query roster differs from its independent pin"
        )
    document = json.loads(raw)
    if (
        document["source_snapshot_id"] != snapshot
        or document["scientific_admission_allowed"] is not False
    ):
        raise ValueError("Historical source query identity or scientific scope differs")
    rows = [
        r
        for r in document["rows"]
        if r["author_lookup_target"] in {"Cerealia-t", "Secale"}
        or r["source_native_id"] in UNMATCHED_IDS
    ]
    if (
        len(rows) != 23
        or len({r["source_native_id"] for r in rows}) != 23
        or any(
            r["review_state"] != "needs_discussion"
            or r["scientific_admission_allowed"] is not False
            for r in rows
        )
    ):
        raise ValueError("Historical source query concepts do not reconcile")
    return rows, raw


def row_identity(sample_id: str, native_id: int) -> str:
    """A sample/concept query slot, not a new native count occurrence."""
    return (
        "reporting:"
        + sha256(
            json.dumps([sample_id, native_id], separators=(",", ":")).encode()
        ).hexdigest()[:24]
    )


def build_inventory(
    counts: dict[str, Any],
    vocabulary: list[dict[str, Any]],
    *,
    original_rows: list[dict[str, Any]] | None = None,
    window_review: dict[str, Any] | None = None,
    expected_review_rows: int | None = None,
) -> dict[str, Any]:
    """Project actual authorized inputs; the argument itself is not a grant.

    Production must call the fresh collector, original source assessment and
    window assessment, not load their serialized receipts as permissions.
    Every declared sample/concept slot survives, including source refusals.
    """
    if counts["source_use"]["purpose"] != CEREAL_OBSERVABILITY:
        raise ValueError("A fresh source-reporting purpose is required")
    samples = {r["sample_id"]: r for r in counts["samples"]}
    if (
        len(samples) != len(counts["samples"])
        or len(samples) != counts["counts"]["samples"]
        or len(counts["observations"]) != counts["counts"]["observations"]
    ):
        raise ValueError(
            "Registered source counts do not conserve their complete roster"
        )
    concepts = {r["source_native_id"]: r for r in vocabulary}
    if (
        not concepts
        or len(concepts) != len(vocabulary)
        or any(
            type(k) is not int
            or k <= 0
            or r["scientific_admission_allowed"] is not False
            for k, r in concepts.items()
        )
    ):
        raise ValueError(
            "Source reporting concepts are repeated or scientifically promoted"
        )
    by_sample: dict[str, dict[int, list[dict[str, Any]]]] = defaultdict(
        lambda: defaultdict(list)
    )
    review = []
    observed_ids = set()
    sample_observations: Counter[str] = Counter()
    for r in counts["observations"]:
        owner = samples.get(r["sample_id"])
        if owner is None or any(
            r[k] != owner[k]
            for k in ("dataset_id", "collection_unit_id", "site_id", "country_code")
        ):
            raise ValueError("Source observation changes its registered owner")
        if r["observation_id"] in observed_ids:
            raise ValueError("Repeated native observation identity")
        observed_ids.add(r["observation_id"])
        sample_observations[r["sample_id"]] += 1
        native = r["source_taxon_id"]
        if (
            type(native) is int
            and native in concepts
            and r["source_use_status"] == "permitted"
        ):
            by_sample[r["sample_id"]][native].append(r)
            target = concepts[native]
            if r["native_pollen_status"] == "literal_source_pollen" and (
                r["source_reported_name"],
                r["source_unit"],
            ) == (target["source_reported_name"], target["source_unit"]):
                review.append(r)
    if expected_review_rows is not None and len(review) != expected_review_rows:
        raise ValueError(
            "Pinned review observation population differs; do not substitute a new roster"
        )
    if any(
        sample_observations[sid] != sample["observation_rows"]
        for sid, sample in samples.items()
    ):
        raise ValueError("Per-sample observations do not conserve their source roster")
    original = {r["sample_id"]: r for r in original_rows or []}
    if len(original) != len(original_rows or []) or any(
        sid not in samples
        or r["dataset_id"] != samples[sid]["dataset_id"]
        or r["native_taxon_id"] != 3926
        for sid, r in original.items()
    ):
        raise ValueError("Original source cells change their matched native owners")
    ages: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in (window_review or {}).get("source_age_rows", []):
        if r["sample_id"] not in samples:
            raise ValueError("Source age is not registered")
        ages[r["sample_id"]].append(r)
    constraints = {r["dataset_id"]: r for r in counts["denominator_constraints"]}
    if len(constraints) != len(counts["denominator_constraints"]) or set(
        constraints
    ) != {r["dataset_id"] for r in samples.values()}:
        raise ValueError(
            "Source method metadata does not cover the registered datasets exactly"
        )
    rows = []
    for sid, sample in sorted(samples.items()):
        constraint = constraints[sample["dataset_id"]]
        if any(
            constraint[k] != sample[k]
            for k in ("site_id", "collection_unit_id", "country_code")
        ):
            raise ValueError("Source method metadata changes owner")
        for native, target in sorted(concepts.items()):
            cells = by_sample[sid][native]
            permitted = sample["source_use_status"] == "permitted"
            state = reporting_state(
                present=bool(cells),
                value=cells[0]["exact_numeric_value"] if len(cells) == 1 else None,
                source_permitted=permitted,
                panel_present=sample["observation_rows"] > 0,
            )
            if (
                permitted
                and cells
                and (
                    len(cells) != 1
                    or any(
                        (r["source_reported_name"], r["source_unit"])
                        != (target["source_reported_name"], target["source_unit"])
                        for r in cells
                    )
                )
            ):
                state = {
                    "status": "ambiguous",
                    "reason": "repeated_or_conflicting_literal_source_channel",
                    "reported_value": None,
                }
            elif (
                permitted
                and cells
                and any(
                    r["native_pollen_status"] != "literal_source_pollen" for r in cells
                )
            ):
                state = {
                    "status": "unavailable",
                    "reason": "native_element_not_qualified_as_pollen",
                    "reported_value": None,
                }
            elif (
                permitted
                and cells
                and any(r["reader_count_status"] != "count_candidate" for r in cells)
            ):
                state = {
                    "status": "unavailable",
                    "reason": "native_count_reader_refused",
                    "reported_value": None,
                }
            extra = original.get(sid) if native == 3926 and permitted else None
            recovered = (
                reporting_state(present=True, value=extra["original_value"])
                if extra is not None and extra["original_value"] is not None
                else state
            )
            rows.append(
                {
                    "row_id": row_identity(sid, native),
                    **{
                        k: sample[k]
                        for k in (
                            "sample_id",
                            "dataset_id",
                            "collection_unit_id",
                            "site_id",
                            "country_code",
                        )
                    },
                    "native_taxon_id": native,
                    "source_name": target["source_reported_name"],
                    "source_unit": target["source_unit"],
                    "historical_lookup": target["author_lookup_target"],
                    "identification_status": "needs_discussion_no_scientific_or_cultivation_admission",
                    "source_use_status": sample["source_use_status"],
                    "metadata_use_status": constraint["metadata_use_status"],
                    "native_status": state["status"],
                    "native_reason": state["reason"],
                    "native_value": state["reported_value"],
                    "reporting_status": recovered["status"],
                    "reported_value": recovered["reported_value"],
                    "original_status": extra["original_status"] if extra else None,
                    "original_row_index": extra["original_row_index"]
                    if extra
                    else None,
                    "original_column": "Sec.c [#]" if extra else None,
                    "reported_source_names_json": json.dumps(
                        [r["source_reported_name"] for r in cells]
                    )
                    if permitted
                    else None,
                    "reported_source_units_json": json.dumps(
                        [r["source_unit"] for r in cells]
                    )
                    if permitted
                    else None,
                    "native_observation_ids_json": json.dumps(
                        [r["observation_id"] for r in cells]
                    )
                    if permitted
                    else None,
                    "native_source_locators_json": json.dumps(
                        [r["native_source_locator"] for r in cells]
                    )
                    if permitted
                    else None,
                    "window_memberships_json": json.dumps(
                        [
                            {
                                k: r.get(k)
                                for k in (
                                    "chronology_id",
                                    "chronology_claim_id",
                                    "window",
                                    "status",
                                )
                            }
                            for r in ages[sid]
                        ]
                    )
                    if ages[sid]
                    else None,
                    "age_use_status": (
                        "separately_assessed_conditional_source_models"
                        if any(
                            age.get("chronology_id") is not None for age in ages[sid]
                        )
                        else "unavailable_native_chronology_identity"
                        if any(
                            age.get("status") == "unresolved_native_chronology_identity"
                            for age in ages[sid]
                        )
                        else "unavailable_assessed_source_age_unreported_or_refused"
                        if ages[sid]
                        else "unavailable_source_age_use_not_assessed"
                    ),
                    "observed_panel_sums_json": sample[
                        "pollen_candidate_sums_by_exact_unit"
                    ]
                    if permitted
                    else None,
                    "terrestrial_denominator_status": sample[
                        "terrestrial_denominator_status"
                    ],
                    "independent_trials": None,
                    "detection_probability": None,
                    "effort_status": "unavailable_original_independent_effort_and_complete_reporting_protocol",
                }
            )
    return {
        "rows": rows,
        "samples": counts["samples"],
        "vocabulary": vocabulary,
        "frame_counts": counts["counts"],
        "slot_count": len(rows),
        "native_status_counts": dict(Counter(r["native_status"] for r in rows)),
        "reporting_status_counts": dict(Counter(r["reporting_status"] for r in rows)),
        "review_audit": {
            "rows": len(review),
            "explicit_zeros": sum(r["exact_integer"] == "0" for r in review),
            "query_scope": "historical direct lookup plus five unmatched IDs; not a scientifically admitted cereal population",
        },
    }
