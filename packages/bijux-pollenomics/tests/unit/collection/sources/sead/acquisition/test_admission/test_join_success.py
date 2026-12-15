"""Require independent admission to reject truthful failed join ledgers."""

from pathlib import Path
from typing import Any, cast

import pytest

from bijux_pollenomics.collection.sources.sead.acquisition.admission.models import (
    _SCOPED_PROFILE,
)
from bijux_pollenomics.collection.sources.sead.acquisition.admission.validation.joins import (
    _recompute_join,
)

from .fixtures import (
    _canonical_bytes,
    _digest,
    _observed_schema,
    _query_receipt,
    _read_json,
    _refresh_manifest,
    _refresh_scoped_receipt,
    _validate,
    _write_fixture,
    _write_json,
)


def _site_reference_snapshot(root: Path, biblio_id: int | None) -> tuple[Path, Path]:
    """Rebuild a coherent capture with a selected bibliography reference."""
    snapshot, decisions = _write_fixture(root)
    baseline = _validate(snapshot, decisions)
    plans = {plan.table: plan for plan in _SCOPED_PROFILE.table_plans}
    tables: dict[str, list[dict[str, Any]]] = {
        path.stem: cast(list[dict[str, Any]], _read_json(path)["rows"])
        for path in (snapshot / "payloads").glob("*.json")
    }
    reference = dict.fromkeys(plans["tbl_site_references"].projection.split(","))
    reference.update(site_reference_id=1, site_id=1, biblio_id=biblio_id)
    tables["tbl_site_references"] = [reference]
    for table, plan in plans.items():
        rows = tables[table]
        requested = sorted(
            {
                row[dependency.field]
                for dependency in plan.dependencies
                for row in tables[dependency.table]
                if row.get(dependency.field) is not None
            }
        )
        payload_path = snapshot / "payloads" / f"{table}.json"
        _write_json(
            payload_path,
            {"schema_version": "sead-table-payload.v1", "table": table, "rows": rows},
        )
        receipt_path = snapshot / "receipts" / f"{table}.json"
        receipt = _read_json(receipt_path)
        scope = {
            **cast(dict[str, object], receipt["spatial_scope"]),
            "kind": "dependency_identity_filter",
            "filter_field": plan.filter_field,
            "filter_ids": requested,
        }
        queries = (
            [_query_receipt(table, rows=rows, spatial_scope=scope)] if requested else []
        )
        schema = _observed_schema(rows)
        receipt.update(
            requested_identities=requested,
            requested_identity_count=len(requested),
            query_count=len(queries),
            query_receipts=queries,
            completion_basis="all_dependency_batches_complete"
            if requested
            else "empty_dependency_identity_set",
            row_count=len(rows),
            canonical_schema=schema,
            canonical_schema_sha256=_digest(_canonical_bytes(schema)),
            content_sha256=_digest(payload_path.read_bytes()),
        )
        _refresh_scoped_receipt(receipt)
        _write_json(receipt_path, receipt)
    identities = {
        key: str(baseline[key])
        for key in ("scope_id", "run_id", "parent_run_id", "build_id")
    }
    edges = [
        _recompute_join(
            plan.edge,
            spec=(
                plan.parent_table,
                plan.child_table,
                plan.parent_key,
                plan.child_key,
                plan.child_foreign_key,
                plan.reference_required,
            ),
            rows_by_table=tables,
            identities=identities,
        )
        for plan in _SCOPED_PROFILE.join_plans
    ]
    _write_json(
        snapshot / "reconciliation" / "joins.json",
        {"schema_version": "sead-join-reconciliations.v1", "edges": edges},
    )
    _refresh_manifest(snapshot)
    return snapshot, decisions


def test_contradictory_complete_manifest_refuses_truthful_failed_join(
    tmp_path: Path,
) -> None:
    snapshot, decisions = _site_reference_snapshot(tmp_path, 999)
    joins = _read_json(snapshot / "reconciliation" / "joins.json")
    edges = cast(list[dict[str, object]], joins["edges"])
    assert [
        (edge["edge"], edge["status"]) for edge in edges if edge["status"] != "complete"
    ] == [("biblio.site_references", "failed")]
    with pytest.raises(
        ValueError, match="join reconciliation failed: biblio.site_references"
    ):
        _validate(snapshot, decisions)


def test_optional_null_reference_and_honest_failed_summary(tmp_path: Path) -> None:
    snapshot, decisions = _site_reference_snapshot(tmp_path / "optional", None)
    scope = cast(dict[str, object], _validate(snapshot, decisions)["declared_scope"])
    assert scope["status"] == "complete_for_declared_relations"
    failed, decisions = _site_reference_snapshot(tmp_path / "failed", 999)
    manifest = _read_json(failed / "manifest.json")
    manifest["status"] = "partial"
    manifest["failed_join_edges"] = ["biblio.site_references"]
    _write_json(failed / "manifest.json", manifest)
    with pytest.raises(ValueError, match="manifest status"):
        _validate(failed, decisions)
    manifest["status"] = "complete"
    _write_json(failed / "manifest.json", manifest)
    with pytest.raises(ValueError, match="manifest failed_join_edges"):
        _validate(failed, decisions)
