"""Bind independently authorized chronology fields to whole-site owners."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import asdict
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.source_evidence import NeotomaEvidence
from bijux_pollenomics.evidence.source_use.materialization import InternalResult

from ..swedish_recent_ages.authorized_claims import reconcile_authorized_claims
from ..swedish_recent_ages.authorized_support import reconcile_authorized_support
from .roster import WholeSiteRoster

CHRONOLOGY_PURPOSE = "swedish-chronology-review"


def target_roster(roster: WholeSiteRoster) -> dict[int, tuple[int, ...]]:
    """Keep the independently registered dataset and sample identities."""
    return chronology_targets(roster.samples)


def chronology_targets(
    samples: Sequence[Mapping[str, Any]],
) -> dict[int, tuple[int, ...]]:
    """Group the registered native sample identities by their dataset owner."""
    targets: dict[int, list[int]] = defaultdict(list)
    for row in samples:
        dataset = int(row["dataset_id"].removeprefix("neotoma:dataset:"))
        sample = int(row["sample_id"].removeprefix("neotoma:sample:"))
        targets[dataset].append(sample)
    return {
        identity: tuple(sorted(samples))
        for identity, samples in sorted(targets.items())
    }


def bind_chronology(
    evidence: NeotomaEvidence,
    roster: WholeSiteRoster,
    granted: Mapping[int, InternalResult],
    refused: Mapping[int, str],
) -> dict[str, dict[str, Any]]:
    """Bind live separately authorized ages for whole-site recovery."""
    return bind_chronology_samples(evidence, roster.samples, granted, refused)


def bind_chronology_samples(
    evidence: NeotomaEvidence,
    samples: Sequence[Mapping[str, Any]],
    granted: Mapping[int, InternalResult],
    refused: Mapping[int, str],
) -> dict[str, dict[str, Any]]:
    """Bind live, separately authorized ages and controls or withhold them.

    `granted` is the current source-use materializer result, not a previously
    serialized permission receipt. A refusal never contains source fields.
    """
    targets = chronology_targets(samples)
    if set(granted) & set(refused) or set(granted) | set(refused) != set(targets):
        raise ValueError("Chronology outcomes do not partition target datasets")
    granted_datasets = {f"neotoma:dataset:{identity}" for identity in granted}
    selected_rows = [row for row in samples if row["dataset_id"] in granted_datasets]
    target_samples = {row["sample_id"] for row in selected_rows}
    target_units = {row["collection_unit_id"] for row in selected_rows}
    sample_rows: dict[str, dict[str, Any]] = {}
    models: dict[str, dict[str, Any]] = {}
    by_dataset: dict[str, list[dict[str, Any]]] = defaultdict(list)
    if target_samples:
        for source in evidence.rows("samples"):
            row = source.payload()
            key = row.get("sample_id")
            if isinstance(key, str) and key in target_samples:
                if key in sample_rows:
                    raise ValueError("Projected sample identity is repeated")
                sample_rows[key] = row
        if set(sample_rows) != target_samples:
            raise ValueError("Projected source sample roster differs")
        for source in evidence.rows("chronologies"):
            row = source.payload()
            if row.get("collection_unit_id") not in target_units:
                continue
            key = row.get("chronology_id")
            if not isinstance(key, str) or not key or key in models:
                raise ValueError("Chronology model identity is missing or duplicated")
            models[key] = row
        for source in evidence.rows("age_claims"):
            claim = source.payload()
            if (
                claim.get("subject_type") == "sample"
                and claim.get("subject_id") in target_samples
            ):
                by_dataset[claim["dataset_id"]].append(claim)
    output: dict[str, dict[str, Any]] = {}
    for identity, sample_ids in targets.items():
        key = f"neotoma:dataset:{identity}"
        if identity in refused:
            reason = refused[identity]
            if not isinstance(reason, str) or not reason:
                raise ValueError("Chronology refusal reason is unavailable")
            output[key] = {"status": "refused", "reason": reason}
            continue
        result = granted[identity]
        if result.plan.purpose != CHRONOLOGY_PURPOSE:
            raise ValueError("Chronology authority has a different purpose")
        snapshot = evidence.manifest().get("source_snapshot_id")
        if (
            not isinstance(snapshot, str)
            or not snapshot.startswith("sha256:")
            or len(result.plan.sources) != 1
            or result.plan.sources[0].native_key != key
            or result.plan.sources[0].source_revision_sha256
            != snapshot.removeprefix("sha256:")
        ):
            raise ValueError("Chronology authority identifies a different source")
        required = {
            (kind, use)
            for kind in ("chronology", "metadata")
            for use in ("analysis", "internal", "derivative")
        } | {("exports", "internal")}
        if (
            set(result.plan.data_classes) != {"chronology", "metadata"}
            or {
                (item.request.data_class, item.request.use)
                for item in result.authorities
            }
            != required
            or any(
                item.request.source != result.plan.sources[0]
                or item.request.purpose != CHRONOLOGY_PURPOSE
                for item in result.authorities
            )
        ):
            raise ValueError(
                "Chronology authority does not cover the required private uses"
            )
        fields = result.value
        if not isinstance(fields, dict) or fields.get("dataset_id") != identity:
            raise ValueError("Chronology source owner differs from the target")
        selected = [row for row in samples if row["dataset_id"] == key]
        if any(
            fields.get("site_id") != int(row["site_id"].removeprefix("neotoma:site:"))
            or fields.get("collection_unit_id")
            != int(row["collection_unit_id"].removeprefix("neotoma:collection-unit:"))
            for row in selected
        ):
            raise ValueError("Chronology site or unit owner differs from the register")
        native_samples = [
            sample_rows[f"neotoma:sample:{sample}"] for sample in sample_ids
        ]
        reconcile_authorized_support(fields, native_samples, None)
        bound = reconcile_authorized_claims(fields, by_dataset[key])
        if set(bound) != {f"neotoma:sample:{sample}" for sample in sample_ids}:
            raise ValueError("Chronology sample roster differs from the register")
        for model_id in {
            claim["chronology_id"]
            for value in bound.values()
            for claim in value["claims"]
            if claim.get("chronology_id") is not None
        }:
            if model_id not in models:
                raise ValueError("Chronology model owner is unavailable")
            reconcile_authorized_support(fields, native_samples, models[model_id])
        output[key] = {
            "status": "permitted",
            "reason": None,
            "samples": bound,
            "sample_support": fields["sample_support"],
            "chronologies": fields["chronologies"],
            "collection_date": fields["collection_date"],
            "authority": {
                "purpose": result.plan.purpose,
                "sources": [asdict(item) for item in result.plan.sources],
                "records": [asdict(item) for item in result.authorities],
            },
        }
    return output
