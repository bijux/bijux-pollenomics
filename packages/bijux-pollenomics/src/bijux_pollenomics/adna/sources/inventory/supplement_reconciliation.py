"""Compare explicitly scoped saved paper, recovery, and supplement inventories."""

from __future__ import annotations

from collections import defaultdict
from hashlib import sha256
import json
import math
from pathlib import Path
from typing import cast

from ....core.records import require_record_rows
from ...workflow.paths import adna_source_library_root
from ..library.specifications import _doi_slug

_INPUTS = (
    "paper_registry.json",
    "supplement_recovery_audit.json",
    "supplement_registry.json",
    "source_artifact_index.json",
)


def _decode_inventory(raw: bytes, name: str) -> dict[str, object]:
    def unique_members(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Duplicate saved inventory member in {name}: {key}")
            result[key] = value
        return result

    def finite_float(text: str) -> float:
        value = float(text)
        if not math.isfinite(value):
            raise ValueError(f"Nonfinite saved inventory value in {name}")
        return value

    def invalid_constant(_text: str) -> None:
        raise ValueError(f"Nonfinite saved inventory value in {name}")

    payload = json.loads(
        raw,
        object_pairs_hook=unique_members,
        parse_float=finite_float,
        parse_constant=invalid_constant,
    )
    if not isinstance(payload, dict) or not isinstance(
        payload.get("schema_version"), str
    ):
        raise ValueError(f"Invalid saved inventory: {name}")
    return payload


def _unique(
    rows: tuple[dict[str, object], ...], field: str
) -> dict[str, dict[str, object]]:
    indexed = {}
    for row in rows:
        raw = row.get(field)
        key = raw.strip() if isinstance(raw, str) else ""
        if field == "paper_doi":
            key = key.lower()
        if not key or key in indexed:
            raise ValueError(f"Missing or duplicate inventory {field}: {key!r}")
        indexed[key] = row
    return indexed


def _present(root: Path, value: object) -> bool:
    if not isinstance(value, str) or not value:
        return False
    relative = Path(value)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError(f"Supplement path escapes data root: {value}")
    candidate = root / relative
    if not candidate.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"Supplement path escapes data root: {value}")
    return candidate.is_file()


def reconcile_saved_supplement_inventory(data_root: Path) -> dict[str, object]:
    """Identify population differences and paths available at the inspected data root."""
    source_root = adna_source_library_root(data_root)
    inputs = {}
    for name in _INPUTS:
        raw = (source_root / name).read_bytes()
        payload = _decode_inventory(raw, name)
        inventory_rows = require_record_rows(payload, "rows")
        if "row_count" in payload and (
            type(payload["row_count"]) is not int
            or payload["row_count"] != len(inventory_rows)
        ):
            raise ValueError(f"Saved inventory row count differs: {name}")
        inputs[name] = (
            inventory_rows,
            {
                "sha256": sha256(raw).hexdigest(),
                "schema_version": payload["schema_version"],
            },
        )

    papers = _unique(inputs["paper_registry.json"][0], "paper_doi")
    recovery = _unique(inputs["supplement_recovery_audit.json"][0], "paper_doi")
    supplements = _unique(inputs["supplement_registry.json"][0], "artifact_id")
    storage = _unique(inputs["source_artifact_index.json"][0], "artifact_id")
    by_doi: dict[str, list[str]] = defaultdict(list)
    unavailable: dict[str, list[str]] = defaultdict(list)
    stored_available: dict[str, set[str]] = defaultdict(set)
    for artifact_id, row in supplements.items():
        raw_doi = row.get("paper_doi")
        if not isinstance(raw_doi, str) or not raw_doi.strip():
            raise ValueError(f"Supplement DOI is missing: {artifact_id}")
        doi = raw_doi.strip().lower()
        by_doi[doi].append(artifact_id)
        index_row = storage.get(artifact_id)
        if index_row is not None and (
            index_row.get("paper_doi") != row.get("paper_doi")
            or index_row.get("local_path") != row.get("local_path")
        ):
            raise ValueError(f"Supplement storage identity differs: {artifact_id}")
        local_name = row.get("local_path")
        if _present(data_root, local_name) or (
            index_row is not None and _present(data_root, index_row.get("storage_path"))
        ):
            if isinstance(local_name, str):
                stored_available[doi].add(local_name)
        else:
            unavailable[doi].append(artifact_id)

    slugs: dict[str, set[str]] = defaultdict(set)
    rows = []
    for doi in sorted(papers.keys() | recovery.keys() | by_doi.keys()):
        slugs[_doi_slug(doi)].add(doi)
        paper = papers.get(doi)
        reviewed = recovery.get(doi)
        present_ids = sorted(set(by_doi[doi]) - set(unavailable[doi]))
        declared = paper.get("expected_supplementary_artifacts", []) if paper else []
        if not isinstance(declared, list) or not all(
            isinstance(path, str) for path in declared
        ):
            raise ValueError(f"Expected supplement paths must be text: {doi}")
        declared_paths = cast(list[str], declared)
        confirmed_absence = (
            paper is not None
            and paper.get("supplementary_verification_status")
            == "supplement_confirmed_absent"
        ) or (
            reviewed is not None
            and reviewed.get("recovery_status") == "confirmed_absent"
        )
        # Recovery status is a claim about a source, not proof of local availability.
        presence_claim = reviewed is not None and reviewed.get("recovery_status") in {
            "archived_and_parseable",
            "local_reference_staged_needs_repo_ingestion",
        }
        rows.append(
            {
                "paper_doi": doi,
                "project_paper": paper is not None,
                "recovery_row": reviewed is not None,
                "recovery_gap": paper is not None
                and reviewed is None
                and not confirmed_absence,
                "confirmed_no_supplements": confirmed_absence
                and not by_doi[doi]
                and not declared_paths
                and not presence_claim,
                "absence_claim_with_supplement_records": confirmed_absence
                and bool(by_doi[doi] or declared_paths),
                "absence_claim_conflicts_presence_status": confirmed_absence
                and presence_claim,
                "available_artifact_ids": present_ids,
                "unavailable_artifact_ids": sorted(unavailable[doi]),
                "unavailable_declared_paths": sorted(
                    path
                    for path in declared_paths
                    if path not in stored_available[doi]
                    and not _present(data_root, path)
                ),
            }
        )
    return {
        "schema_version": "adna-supplement-inventory-reconciliation.v1",
        "claim_scope": "saved_inventory_roles_and_current_file_presence",
        "source_rights": "not_assessed_by_inventory",
        "input_receipts": {name: value[1] for name, value in inputs.items()},
        "project_paper_count": len(papers),
        "recovery_doi_count": len(recovery),
        "supplement_artifact_count": len(supplements),
        "supplement_doi_count": sum(bool(ids) for ids in by_doi.values()),
        "ambiguous_storage_slugs": {
            slug: sorted(dois) for slug, dois in sorted(slugs.items()) if len(dois) > 1
        },
        "rows": rows,
    }
