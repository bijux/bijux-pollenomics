"""Construct the complete registered sample ledger through governed Neotoma readers."""

from __future__ import annotations

from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics.analysis.lra.materialization.neotoma.accounting import (
    source_accounting,
)
from bijux_pollenomics.analysis.lra.materialization.neotoma.pollen_screen import (
    assess_neotoma_pollen_screen,
)
from bijux_pollenomics.collection.sources.neotoma.relational.identifiers import digest
from bijux_pollenomics.collection.sources.neotoma.source_evidence import (
    read_neotoma_evidence,
)
from bijux_pollenomics.core.filesystem import read_regular_file

from .denominators import dataset_constraints
from .measurements import classify_measurement, summarize_sample
from .native import native_tokens, observation_token


def require_register_sources(
    provenance: dict[str, Any],
    manifest: dict[str, Any],
    manifest_bytes: bytes,
    screen: dict[str, Any],
    screen_bytes: bytes,
) -> None:
    """A register, screen and raw materialization must name one frozen source."""
    if (
        provenance["source_snapshot"] != manifest["source_snapshot_id"]
        or provenance["relational_manifest_sha256"]
        != sha256(manifest_bytes).hexdigest()
        or provenance["screen_sha256"] != sha256(screen_bytes).hexdigest()
        or screen["source_snapshot_id"] != manifest["source_snapshot_id"]
        or screen["normalized_manifest_sha256"] != sha256(manifest_bytes).hexdigest()
        or screen["normalized_build_id"] != manifest["build_id"]
    ):
        raise ValueError("Register, screen and source authority identities differ")


def collect(
    raw_root: Path,
    normalized_root: Path,
    register: Path,
    register_sha256: str,
    retained_screen: Path,
) -> dict[str, Any]:
    """Keep actual reader decisions, original numeric tokens and every register sample."""
    import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]
    import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]

    from ..swedish_register.coverage import coverage

    register_bytes = read_regular_file(register, max_bytes=64 * 1024 * 1024)
    if sha256(register_bytes).hexdigest() != register_sha256:
        raise ValueError("Register differs from its declared identity")
    table = pq.read_table(pa.BufferReader(register_bytes))
    register_coverage = coverage(table)
    provenance = register_coverage["provenance"]
    register_rows = table.to_pylist()
    samples = {r["sample_id"]: r for r in register_rows if r["entity_kind"] == "sample"}
    datasets = {
        r["dataset_id"]: r for r in register_rows if r["entity_kind"] == "dataset"
    }
    screen_bytes = read_regular_file(retained_screen, max_bytes=128 * 1024 * 1024)
    retained = json.loads(screen_bytes)
    evidence = read_neotoma_evidence(raw_root, normalized_root)
    manifest = evidence.manifest()
    require_register_sources(
        provenance, manifest, evidence.manifest_bytes, retained, screen_bytes
    )
    fresh_screen = assess_neotoma_pollen_screen(evidence).as_dict()
    fresh_decisions = {r["sample_id"]: r for r in fresh_screen["sample_decisions"]}
    retained_decisions = {r["sample_id"]: r for r in retained["sample_decisions"]}
    if any(
        key not in retained_decisions
        or any(
            retained_decisions[key][field] != row[field]
            for field in (
                "dataset_id",
                "collection_unit_id",
                "site_id",
                "country_code",
                "screen_status",
            )
        )
        for key, row in samples.items()
    ):
        raise ValueError("Register sample differs from its retained screen decision")
    accounting = source_accounting(evidence, None)
    for key, sample in samples.items():
        actual = accounting.indexes["samples"].get(key)
        if actual is None or any(
            actual.payload()[k] != sample[k]
            for k in ("dataset_id", "collection_unit_id", "site_id", "country_code")
        ):
            raise ValueError("Registered sample differs from the actual source reader")
    native = native_tokens(evidence, samples)
    observations = []
    by_sample: dict[str, list[dict[str, Any]]] = defaultdict(list)
    seen: set[str] = set()
    for source in evidence.rows("observations"):
        row = source.payload()
        if row["sample_id"] not in samples:
            continue
        token = observation_token(row, native, seen)
        record = accounting.observation(source)
        item = classify_measurement(
            record, token["numeric_token"], value_present=token["value_present"]
        )
        item["native_source_locator"] = json.dumps(token["locator"], sort_keys=True)
        item["native_payload_sha256"] = token["payload_digest"]
        item["retained_screen_status"] = samples[row["sample_id"]]["screen_status"]
        item["current_screen_status"] = fresh_decisions[row["sample_id"]][
            "screen_status"
        ]
        observations.append(item)
        by_sample[row["sample_id"]].append(item)
    if seen != native.keys():
        raise ValueError(
            "Projected observations do not cover the native registered frame"
        )
    sample_rows = [
        summarize_sample(row, by_sample[key]) for key, row in sorted(samples.items())
    ]
    for row in sample_rows:
        row["current_screen_status"] = fresh_decisions[row["sample_id"]][
            "screen_status"
        ]
    digitized_datasets = {
        r["dataset_id"]
        for r in observations
        if isinstance(r["source_unit"], str)
        and r["source_unit"].strip() == "NISP digitized"
    }
    constraints = []
    for key, owner in sorted(datasets.items()):
        dataset_source = accounting.indexes["datasets"].get(key)
        if dataset_source is None:
            constraints.append(
                {
                    **owner,
                    "terrestrial_sum_status": "no_materialized_dataset",
                    "denominator_admission": "not_admitted",
                }
            )
        else:
            constraints.append(
                dataset_constraints(
                    dataset_source.payload(), has_digitized=key in digitized_datasets
                )
            )
    if sum(r["observation_rows"] for r in sample_rows) != len(observations):
        raise ValueError("Per-sample count balance does not reconcile")
    worked = {}
    for name in (
        "native_pollen_integer_candidate",
        "digitized_pollen_integer_candidate",
        "reader_refused",
    ):
        matches = [
            r
            for r in observations
            if r["country_code"] == "SE" and r["accounting_disposition"] == name
        ]
        if matches:
            worked[name] = matches[0]
    fractional = [
        r
        for r in observations
        if r["country_code"] == "SE"
        and r["numeric_status"] == "fractional"
        and r["source_element_status"] == "source_label_pollen"
    ]
    if fractional:
        worked["fractional_pollen"] = fractional[0]
    evidence.assert_unchanged()
    if (
        read_regular_file(register, max_bytes=64 * 1024 * 1024) != register_bytes
        or read_regular_file(retained_screen, max_bytes=128 * 1024 * 1024)
        != screen_bytes
    ):
        raise ValueError("Register or retained screen changed during the audit")
    return {
        "samples": sample_rows,
        "observations": observations,
        "denominator_constraints": constraints,
        "source_snapshot_id": manifest["source_snapshot_id"],
        "worked_measurements": worked,
        "source_inputs": evidence.input_records(),
        "register_sha256": register_sha256,
        "retained_screen_sha256": sha256(screen_bytes).hexdigest(),
        "current_screen_digest": digest(fresh_screen),
        "register_coverage": register_coverage,
        "counts": {
            "samples": len(sample_rows),
            "observations": len(observations),
            "datasets": len(datasets),
        },
        "outside_register_scope": {
            "materialized_samples": manifest["surfaces"]["samples"]["row_count"]
            - len(samples),
            "materialized_observations": manifest["surfaces"]["observations"][
                "row_count"
            ]
            - len(observations),
        },
        "countries": {
            country: {
                "samples": sum(r["country_code"] == country for r in sample_rows),
                "observations": sum(r["country_code"] == country for r in observations),
            }
            for country in sorted({r["country_code"] for r in sample_rows})
        },
        "accounting_dispositions": dict(
            Counter(r["accounting_disposition"] for r in observations)
        ),
        "scope": "Source observation accounting, not an approved terrestrial pollen sum, measured grain count, or LRA admission.",
        "numerical_precision_scope": "Exact tokens in the retained raw JSON, not original measured rounding precision.",
    }
