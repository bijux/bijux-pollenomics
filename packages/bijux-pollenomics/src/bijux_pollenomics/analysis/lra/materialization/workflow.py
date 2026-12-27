"""Publish a complete refused-source ledger without executing a numerical model."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
import hashlib
from pathlib import Path
from typing import Any

from bijux_pollenomics.evidence.sources.neotoma.contract import COUNTRY_CODES

from .models import AdmissionReport, canonical_bytes, producer_identity
from .neotoma.accounting import MISSING_LRA_EVIDENCE, source_accounting
from .output import admission_stage
from .paths import checked_output_directory
from .reading import NeotomaEvidence, read_neotoma_evidence


def output_destination(path: Path, evidence: NeotomaEvidence) -> Path:
    """Refuse unsafe or source-overlapping output before creating any files."""
    return checked_output_directory(
        path, input_roots=(evidence.raw_root, evidence.normalized_root)
    )


def run_materialization(
    *,
    raw_root: Path,
    normalized_root: Path,
    output_directory: Path,
    selected_sample_ids: Sequence[str] | None,
) -> AdmissionReport:
    """Reconcile every source row, with an explicit selected/unselected partition."""
    producer = producer_identity()
    evidence = read_neotoma_evidence(raw_root, normalized_root)
    destination = output_destination(output_directory, evidence)
    accounting = source_accounting(evidence, selected_sample_ids)
    with admission_stage(
        destination, (evidence.raw_root, evidence.normalized_root)
    ) as stage:
        countries: dict[str, Counter[str]] = {code: Counter() for code in COUNTRY_CODES}
        count_statuses: Counter[str] = Counter()
        total_observations = selected_observations = orphaned_observations = 0

        def observations() -> Iterable[bytes]:
            nonlocal total_observations, selected_observations, orphaned_observations
            for source in evidence.rows("observations"):
                record = accounting.observation(source)
                total_observations += 1
                selected = record["selected"]
                selected_observations += int(selected)
                source_record = record["source_observation"]
                orphaned_observations += int(
                    source_record["sample_id"] not in accounting.indexes["samples"]
                )
                country = countries[source_record["country_code"]]
                country["available_observations"] += 1
                country[
                    "selected_observations" if selected else "unselected_observations"
                ] += 1
                count_statuses[record["count_status"]] += 1
                yield canonical_bytes(record)

        def samples() -> Iterable[bytes]:
            for source in accounting.indexes["samples"].values():
                record = accounting.sample(source)
                country = countries[record["source_sample"]["country_code"]]
                country["available_samples"] += 1
                country[
                    "selected_samples" if record["selected"] else "unselected_samples"
                ] += 1
                yield canonical_bytes(record)

        stage.write_rows("observations.jsonl", observations())
        stage.write_rows("samples.jsonl", samples())
        for surface in ("conflicts", "orphans"):
            stage.write_rows(
                f"{surface}.jsonl",
                (
                    canonical_bytes(
                        {
                            "source_locator": row.locator(),
                            "source_record": row.payload(),
                        }
                    )
                    for row in accounting.indexes[surface].values()
                ),
            )
        manifest = evidence.manifest()
        expected_observations = manifest["surfaces"]["observations"]["row_count"]
        if total_observations != expected_observations:
            raise ValueError(
                "Observation accounting does not cover the source denominator"
            )
        artifacts = sorted(stage.artifacts, key=lambda item: str(item["path"]))
        fields = (
            "available_samples",
            "selected_samples",
            "unselected_samples",
            "available_observations",
            "selected_observations",
            "unselected_observations",
        )
        payload: dict[str, Any] = {
            "schema_version": "neotoma-lra-admission-audit.v1",
            "source_family": "neotoma",
            "source_snapshot_id": manifest["source_snapshot_id"],
            "normalized_build_id": manifest["build_id"],
            "normalized_manifest_sha256": hashlib.sha256(
                evidence.manifest_bytes
            ).hexdigest(),
            "inputs": evidence.input_records(),
            "artifacts": artifacts,
            "producer": producer,
            "selection": {
                "mode": "all_source_samples"
                if selected_sample_ids is None
                else "explicit_sample_ids",
                "sample_ids": sorted(accounting.selected_samples),
            },
            "available_samples": len(accounting.indexes["samples"]),
            "selected_samples": len(accounting.selected_samples),
            "unselected_samples": len(accounting.indexes["samples"])
            - len(accounting.selected_samples),
            "available_observations": total_observations,
            "selected_observations": selected_observations,
            "unselected_observations": total_observations - selected_observations,
            "observations_without_materialized_sample": orphaned_observations,
            "count_status_counts": dict(sorted(count_statuses.items())),
            "source_conflicts": len(accounting.indexes["conflicts"]),
            "source_orphans": len(accounting.indexes["orphans"]),
            "source_surface_row_counts": {
                name: value["row_count"] for name, value in manifest["surfaces"].items()
            },
            "country_accounting": {
                code: {key: counts[key] for key in fields}
                for code, counts in countries.items()
            },
            "lra_admission_status": "refused",
            "lra_accepted_samples": 0,
            "executable_request": None,
            "reason_codes": list(MISSING_LRA_EVIDENCE),
            "count_semantics": "necessary_count_candidates_only_not_approved_taxa_or_pollen_denominators",
            "scientific_review_status": "not_supplied",
        }
        manifest_content = canonical_bytes(payload)
        evidence.assert_unchanged()
        if producer_identity() != producer:
            raise ValueError(
                "Host producer implementation changed during admission audit"
            )
        output_destination(destination, evidence)
        stage.publish(manifest_content)
        return AdmissionReport(
            destination,
            hashlib.sha256(manifest_content).hexdigest(),
            len(accounting.indexes["samples"]),
            len(accounting.selected_samples),
            total_observations,
            selected_observations,
        )
