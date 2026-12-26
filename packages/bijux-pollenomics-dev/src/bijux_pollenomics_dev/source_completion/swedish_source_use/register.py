"""Reconcile a caller-pinned Swedish register into an unresolved use matrix."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import hashlib
from importlib import import_module
import io
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics.evidence.source_use.decisions import DATA_CLASSES, USES


@dataclass(frozen=True)
class UseMatrix:
    """Private source metadata and unresolved use decisions; no source rights granted."""

    rows: tuple[dict[str, Any], ...]
    summary: dict[str, Any]
    register_sha256: str


def _read_register(raw: bytes) -> Any:
    """Load the optional source-register dependency only for this producer."""
    from bijux_pollenomics_dev.source_completion.swedish_register.coverage import (
        coverage,
    )

    table = import_module("pyarrow.parquet").read_table(io.BytesIO(raw))
    coverage(table)
    return table


def build_use_matrix(
    rows: list[dict[str, Any]], source_snapshot_id: str
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Preserve all register identities while keeping actual permissions unassessed."""
    if (
        not isinstance(source_snapshot_id, str)
        or not source_snapshot_id.startswith("sha256:")
        or len(source_snapshot_id) != 71
        or any(c not in "0123456789abcdef" for c in source_snapshot_id[7:])
    ):
        raise ValueError("Register source snapshot is invalid")
    keys = {
        "site": "site_id",
        "collection_unit": "collection_unit_id",
        "dataset": "dataset_id",
        "sample": "sample_id",
    }
    indexes: dict[str, dict[str, dict[str, Any]]] = {kind: {} for kind in keys}
    for row in rows:
        kind = row.get("entity_kind")
        if not isinstance(kind, str) or kind not in keys:
            raise ValueError("Register entity kind is invalid")
        identity = row.get(keys[kind])
        if not isinstance(identity, str) or not identity or identity in indexes[kind]:
            raise ValueError("Register source identity is missing or duplicated")
        indexes[kind][identity] = row
    sites, units, datasets, samples = (
        indexes[kind] for kind in ("site", "collection_unit", "dataset", "sample")
    )
    for unit_row in units.values():
        if (
            not isinstance(unit_row.get("site_id"), str)
            or unit_row["site_id"] not in sites
        ):
            raise ValueError("Register unit owner is missing")
    for dataset_row in datasets.values():
        unit_key = dataset_row.get("collection_unit_id")
        unit = units.get(unit_key) if isinstance(unit_key, str) else None
        if unit is None or dataset_row.get("site_id") != unit.get("site_id"):
            raise ValueError("Register dataset owner differs")
    counts: Counter[str] = Counter()
    for sample in samples.values():
        dataset_key = sample.get("dataset_id")
        dataset = datasets.get(dataset_key) if isinstance(dataset_key, str) else None
        if dataset is None or any(
            sample.get(field) != dataset.get(field)
            for field in ("site_id", "collection_unit_id")
        ):
            raise ValueError("Register sample owner differs")
        counts[sample["dataset_id"]] += 1
    matrix = [
        {
            "source_key": identity,
            "site_id": dataset["site_id"],
            "collection_unit_id": dataset["collection_unit_id"],
            "source_snapshot_id": source_snapshot_id,
            "data_class": data_class,
            "use": use,
            "permission_status": "not_assessed",
            "authorization": "not_granted",
            "source_owner_disposition": dataset.get("source_owner_disposition"),
            "registered_samples": counts[identity],
            "evidence_revision": None,
            "decision_id": None,
        }
        for identity, dataset in sorted(datasets.items())
        for data_class in sorted(DATA_CLASSES)
        for use in sorted(USES)
    ]
    if {row["source_key"] for row in matrix} != set(datasets) or sum(
        counts.values()
    ) != len(samples):
        raise ValueError("Register identities or sample counts were lost")
    return matrix, {
        "sites": len(sites),
        "collection_units": len(units),
        "datasets": len(datasets),
        "samples": len(samples),
        "matrix_rows": len(matrix),
        "granted_use_decisions": 0,
    }


def capture_use_matrix(path: Path, expected_sha256: str) -> UseMatrix:
    """Read exact register bytes without opening source counts or inferring rights."""
    if len(expected_sha256) != 64 or any(
        c not in "0123456789abcdef" for c in expected_sha256
    ):
        raise ValueError("Register SHA-256 must be lowercase and complete")
    raw = read_regular_file(path, max_bytes=128 * 1024 * 1024)
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("Register differs from its declared identity")
    table = _read_register(raw)
    metadata = json.loads((table.schema.metadata or {})[b"bijux.source_register"])
    if metadata.get("schema_version") != "swedish-source-register.v2":
        raise ValueError("Source-use review requires the owner-qualified register")
    rows, summary = build_use_matrix(table.to_pylist(), metadata.get("source_snapshot"))
    if read_regular_file(path, max_bytes=128 * 1024 * 1024) != raw:
        raise ValueError("Register changed during use review")
    return UseMatrix(
        tuple(rows),
        {
            **summary,
            "source_snapshot_id": metadata["source_snapshot"],
            "owner_evidence_status": metadata["owner_evidence_status"],
            "register_query_sha256": metadata["query_sha256"],
            "scope": "Metadata-only baseline; source owner disposition is not a use permission. Query membership inherits the caller-pinned register.",
        },
        expected_sha256,
    )
