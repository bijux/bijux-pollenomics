"""Capture registered dating controls under an evaluated private source use."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import asdict
from hashlib import sha256
from importlib import import_module
import io
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.client import positive_native_id
from bijux_pollenomics.collection.sources.neotoma.source_evidence import (
    read_neotoma_evidence,
)
from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics.evidence.source_use.decisions import (
    DecisionRecord,
    DecisionVerifier,
)

from ..pollen_count_balance.source import require_register_sources
from ..swedish_recent_ages.authorized_support import reconcile_authorized_support
from ..swedish_source_use.neotoma_chronology import materialize_selected_chronology
from ..swedish_source_use.purposes import DATING_CONTROL_LINEAGE
from .dating_control_graph import build_occurrence_graph as build_occurrence_graph

_MAX_INPUT = 128 * 1024 * 1024


def _native_key(value: object, kind: str) -> int:
    prefix = f"neotoma:{kind}:"
    if not isinstance(value, str) or not value.startswith(prefix):
        raise ValueError("Registered native identity is unavailable")
    number = positive_native_id(value[len(prefix) :], allow_decimal_text=True)
    if value != f"{prefix}{number}":
        raise ValueError("Registered native identity is not canonical")
    return number


def capture_dating_graph(
    raw_root: Path,
    normalized_root: Path,
    register: Path,
    register_sha256: str,
    retained_screen: Path,
    *,
    policy: Path,
    capture_receipt: Path,
    trusted_capture_sha256: str,
    public_responses: Path,
    historical_records: Path,
    reviewer_records: Sequence[DecisionRecord] = (),
    reviewer_context: Mapping[str, str] | None = None,
    verify_reviewer: DecisionVerifier | None = None,
) -> dict[str, Any]:
    """Capture all registered owners, retaining a refusal for each denied dataset.

    Authority is evaluated afresh for this purpose. Source identity, registered
    sample owners and detached native chronology fields are reconciled before
    constructing the private graph. This does not admit ages or prove core
    independence, chronology accuracy, or a right to publicly release the data.
    """
    from ..swedish_register.coverage import coverage

    register_bytes = read_regular_file(register, max_bytes=_MAX_INPUT)
    if sha256(register_bytes).hexdigest() != register_sha256:
        raise ValueError("Register differs from its declared identity")
    table = import_module("pyarrow.parquet").read_table(io.BytesIO(register_bytes))
    summary = coverage(table)
    rows = table.to_pylist()
    registered_samples = {
        row["sample_id"]: row for row in rows if row["entity_kind"] == "sample"
    }
    registered_datasets = {
        row["dataset_id"]: row for row in rows if row["entity_kind"] == "dataset"
    }
    screen_bytes = read_regular_file(retained_screen, max_bytes=_MAX_INPUT)
    screen = json.loads(screen_bytes)
    evidence = read_neotoma_evidence(raw_root, normalized_root)
    require_register_sources(
        summary["provenance"],
        evidence.manifest(),
        evidence.manifest_bytes,
        screen,
        screen_bytes,
    )
    provenance = summary["provenance"]
    if (
        provenance.get("schema_version") != "swedish-source-register.v2"
        or provenance.get("owner_evidence_status") != evidence.owner_evidence_status
        or provenance.get("unresolved_inventory_occurrences")
        != evidence.unresolved_inventory_occurrences
    ):
        raise ValueError("Register source-owner evidence differs")
    selected_sites = {row["site_id"] for row in rows if row["entity_kind"] == "site"}
    owner_statuses = dict(evidence.selected_owner_statuses)
    native_datasets: dict[str, dict[str, Any]] = {}
    for source in evidence.rows("datasets"):
        row = source.payload()
        if row.get("site_id") not in selected_sites:
            continue
        identity = row.get("dataset_id")
        if not isinstance(identity, str) or identity in native_datasets:
            raise ValueError("Native source repeats a selected dataset")
        native_datasets[identity] = row
    if native_datasets.keys() != registered_datasets.keys():
        raise ValueError("Registered dataset roster differs from native evidence")
    for identity, row in registered_datasets.items():
        native = native_datasets[identity]
        if any(
            native.get(field) != row.get(field)
            for field in ("site_id", "collection_unit_id", "country_code")
        ) or row.get("source_owner_disposition") != owner_statuses.get(
            identity, "unverified"
        ):
            raise ValueError("Registered dataset differs from its source owner")
    decisions = {row["sample_id"]: row for row in screen["sample_decisions"]}
    if len(decisions) != len(screen["sample_decisions"]):
        raise ValueError("Retained source screen repeats a sample identity")
    selected: dict[str, dict[str, Any]] = {}
    for source in evidence.rows("samples"):
        row = source.payload()
        identity = row.get("sample_id")
        if row.get("site_id") in selected_sites and identity not in registered_samples:
            raise ValueError("Register omits a native sample at a selected site")
        if not isinstance(identity, str):
            continue
        if identity not in registered_samples:
            continue
        if identity in selected:
            raise ValueError("Native source repeats a registered sample")
        expected = registered_samples[identity]
        decision = decisions.get(identity)
        fields = ("dataset_id", "collection_unit_id", "site_id", "country_code")
        if (
            any(row.get(field) != expected.get(field) for field in fields)
            or not isinstance(decision, dict)
            or any(decision.get(field) != expected.get(field) for field in fields)
        ):
            raise ValueError("Register, screen and native sample owners differ")
        selected[identity] = row
    if selected.keys() != registered_samples.keys():
        raise ValueError("Registered sample roster differs from native evidence")
    targets: dict[int, list[int]] = defaultdict(list)
    for identity, row in selected.items():
        dataset = _native_key(row["dataset_id"], "dataset")
        targets[dataset].append(_native_key(identity, "sample"))
    dataset_ids = {_native_key(key, "dataset") for key in registered_datasets}
    if not set(targets) <= dataset_ids:
        raise ValueError("Registered sample has an unknown dataset owner")
    source_roster = {key: tuple(sorted(values)) for key, values in targets.items()}
    captured: dict[Path, bytes | None] = {}
    paths = [policy, capture_receipt]
    paths += [public_responses / f"{identity}.json" for identity in sorted(dataset_ids)]
    from ..swedish_source_use.historical_neotoma import REVIEWED_DATACITE

    paths += [
        historical_records / f"datacite-{identity}-{index}.json"
        for identity in sorted(dataset_ids & REVIEWED_DATACITE.keys())
        for index in (0, 1)
    ]
    for path in paths:
        if path.is_symlink():
            raise ValueError("A source-use input is a symbolic link")
        captured[path] = (
            read_regular_file(path, max_bytes=_MAX_INPUT) if path.exists() else None
        )
    policy_bytes, receipt_bytes = captured[policy], captured[capture_receipt]
    if policy_bytes is None or receipt_bytes is None:
        raise ValueError("The source policy or capture receipt is unavailable")
    public = {
        identity: raw
        for identity in dataset_ids
        if (raw := captured[public_responses / f"{identity}.json"]) is not None
    }
    if source_roster:
        granted, refused = materialize_selected_chronology(
            evidence,
            source_roster,
            policy_bytes=policy_bytes,
            capture_receipt_bytes=receipt_bytes,
            trusted_capture_sha256=trusted_capture_sha256,
            public_responses=public,
            historical_records=historical_records,
            purpose=DATING_CONTROL_LINEAGE,
            reviewer_records=tuple(reviewer_records),
            reviewer_context=dict(reviewer_context or {}),
            verify_reviewer=verify_reviewer,
        )
    else:
        granted, refused = {}, {}
    if set(granted) & set(refused) or set(granted) | set(refused) != set(targets):
        raise ValueError("Chronology authority does not partition the selected roster")
    inventory: dict[int, Mapping[str, Any]] = {}
    authorities: dict[str, Any] = {}
    for identity, result in granted.items():
        if (
            result.plan.purpose != DATING_CONTROL_LINEAGE
            or len(result.plan.sources) != 1
            or result.plan.sources[0].native_key != f"neotoma:dataset:{identity}"
            or set(result.plan.data_classes) != {"chronology", "metadata"}
        ):
            raise ValueError("Chronology authority differs from the selected source")
        fields = result.value
        roster = [
            row
            for row in selected.values()
            if row["dataset_id"] == f"neotoma:dataset:{identity}"
        ]
        reconcile_authorized_support(fields, roster, None)
        inventory[identity] = fields
        authorities[str(identity)] = {
            "sources": [asdict(source) for source in result.plan.sources],
            "purpose": result.plan.purpose,
            "records": [asdict(record) for record in result.authorities],
        }
    graph = build_occurrence_graph(inventory)
    evidence.assert_unchanged()
    if (
        read_regular_file(register, max_bytes=_MAX_INPUT) != register_bytes
        or read_regular_file(retained_screen, max_bytes=_MAX_INPUT) != screen_bytes
    ):
        raise ValueError("Register or retained screen changed during capture")
    for path, original in captured.items():
        if path.is_symlink():
            raise ValueError("A source-use input changed to a symbolic link")
        current = (
            read_regular_file(path, max_bytes=_MAX_INPUT) if path.exists() else None
        )
        if current != original:
            raise ValueError("A source-use input changed during capture")
    return {
        "schema_version": "swedish-dating-control-capture.v1",
        "register_sha256": register_sha256,
        "screen_sha256": sha256(screen_bytes).hexdigest(),
        "source_snapshot_id": evidence.manifest()["source_snapshot_id"],
        "source_owner_evidence_status": evidence.owner_evidence_status,
        "source_input_records": evidence.input_records(),
        "authority_inputs": {
            str(path): sha256(raw).hexdigest() if raw is not None else None
            for path, raw in captured.items()
        },
        "registered_datasets": len(dataset_ids),
        "registered_samples": len(registered_samples),
        "authorities": authorities,
        "refusals": {
            **{str(key): value for key, value in refused.items()},
            **{
                str(key): "no_registered_samples"
                for key in dataset_ids - targets.keys()
            },
        },
        "graph": graph,
        "scope": "private source-control evidence; no scientific chronology or independence admission",
    }
