"""Saved supplement inventories keep source role and availability separate."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from bijux_pollenomics.adna.sources.inventory.supplement_reconciliation import (
    reconcile_saved_supplement_inventory,
)
from bijux_pollenomics.adna.workflow.paths import adna_source_library_root


def _save(root: Path, name: str, rows: list[dict[str, object]]) -> None:
    root.mkdir(parents=True, exist_ok=True)
    (root / name).write_text(
        json.dumps({"schema_version": "saved-fixture.v1", "rows": rows})
    )


def test_inventory_reconciles_roles_without_granting_completeness(
    tmp_path: Path,
) -> None:
    registry = adna_source_library_root(tmp_path)
    missing, absent = "10.1234/a/b-c", "10.1234/no-supplement"
    auxiliary = "10.1234/a-b/c"
    _save(
        registry,
        "paper_registry.json",
        [
            {
                "paper_doi": missing,
                "expected_supplementary_artifacts": ["missing/table.xlsx"],
            },
            {
                "paper_doi": absent,
                "supplementary_verification_status": "supplement_confirmed_absent",
            },
        ],
    )
    _save(
        registry,
        "supplement_recovery_audit.json",
        [
            {"paper_doi": auxiliary},
            {"paper_doi": absent, "recovery_status": "confirmed_absent"},
        ],
    )
    supplements = [
        {
            "artifact_id": "paper-s1",
            "paper_doi": missing,
            "local_path": "missing/table.xlsx",
        },
        {
            "artifact_id": "aux-s1",
            "paper_doi": auxiliary,
            "local_path": "aux/table.xlsx",
        },
    ]
    _save(registry, "supplement_registry.json", supplements)
    compressed = tmp_path / "aux/table.xlsx.gz"
    compressed.parent.mkdir()
    compressed.write_bytes(b"recorded container")
    _save(
        registry,
        "source_artifact_index.json",
        [
            {**supplements[1], "storage_path": "aux/table.xlsx.gz"},
        ],
    )
    result = reconcile_saved_supplement_inventory(tmp_path)
    rows = {row["paper_doi"]: row for row in result["rows"]}
    assert rows[missing]["recovery_gap"]
    assert rows[missing]["unavailable_artifact_ids"] == ["paper-s1"]
    assert rows[missing]["unavailable_declared_paths"] == ["missing/table.xlsx"]
    assert not rows[auxiliary]["project_paper"]
    assert not rows[auxiliary]["recovery_gap"]
    assert rows[auxiliary]["available_artifact_ids"] == ["aux-s1"]
    assert rows[absent]["confirmed_no_supplements"]
    assert not rows[absent]["absence_claim_with_supplement_records"]
    assert not rows[missing]["absence_claim_with_supplement_records"]
    assert result["ambiguous_storage_slugs"] == {"10.1234-a-b-c": [auxiliary, missing]}
    assert result["source_rights"] == "not_assessed_by_inventory"

    _save(
        registry,
        "source_artifact_index.json",
        [
            {
                **supplements[1],
                "paper_doi": missing,
                "storage_path": "aux/table.xlsx.gz",
            },
        ],
    )
    with pytest.raises(ValueError, match="storage identity differs"):
        reconcile_saved_supplement_inventory(tmp_path)


def test_absence_and_recorded_supplement_claims_are_reported_without_epoch_inference(
    tmp_path: Path,
) -> None:
    registry = adna_source_library_root(tmp_path)
    doi = "10.1234/example"
    _save(
        registry,
        "paper_registry.json",
        [
            {
                "paper_doi": doi,
                "expected_supplementary_artifacts": ["missing/table.xlsx"],
            }
        ],
    )
    _save(
        registry,
        "supplement_recovery_audit.json",
        [{"paper_doi": doi, "recovery_status": "confirmed_absent"}],
    )
    _save(
        registry,
        "supplement_registry.json",
        [{"artifact_id": "s1", "paper_doi": doi, "local_path": "missing/table.xlsx"}],
    )
    _save(registry, "source_artifact_index.json", [])
    row = reconcile_saved_supplement_inventory(tmp_path)["rows"][0]
    assert row["absence_claim_with_supplement_records"] is True
    assert row["confirmed_no_supplements"] is False
    assert row["unavailable_artifact_ids"] == ["s1"]
