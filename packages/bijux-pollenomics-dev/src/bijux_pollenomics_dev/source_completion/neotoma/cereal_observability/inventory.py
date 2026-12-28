"""Conserve the register while keeping reporting and identification orthogonal."""

from __future__ import annotations

from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics.core.filesystem import read_regular_file

from ...swedish_source_use.purposes import CEREAL_OBSERVABILITY
from .projection import project_row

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
            rows.append(
                project_row(
                    sample,
                    target,
                    by_sample[sid][native],
                    constraint,
                    ages[sid],
                    original,
                )
            )
    return {
        "rows": rows,
        "samples": counts["samples"],
        "vocabulary": vocabulary,
        "query_observations": [
            cell
            for groups in by_sample.values()
            for cells in groups.values()
            for cell in cells
        ],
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
