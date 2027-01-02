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


@pytest.mark.parametrize(
    "name,duplicate",
    [
        ("paper_registry.json", '{"paper_doi":"10/a","paper_doi":"10/b"}'),
        (
            "supplement_recovery_audit.json",
            '{"paper_doi":"10/a","recovery_status":"confirmed_absent","recovery_status":"archived_and_parseable"}',
        ),
        (
            "supplement_registry.json",
            '{"artifact_id":"a","artifact_id":"b","paper_doi":"10/a"}',
        ),
        (
            "source_artifact_index.json",
            '{"artifact_id":"a","storage_path":"x","storage_path":"y"}',
        ),
    ],
)
def test_reconciliation_rejects_ambiguous_saved_owners(
    tmp_path: Path, name: str, duplicate: str
) -> None:
    root = adna_source_library_root(tmp_path)
    for other in (
        "paper_registry.json",
        "supplement_recovery_audit.json",
        "supplement_registry.json",
        "source_artifact_index.json",
    ):
        _save(root, other, [])
    source = root / name
    source.write_text(
        '{"schema_version":"saved-fixture.v1","rows":[' + duplicate + "]}",
        encoding="utf-8",
    )
    original = source.read_bytes()
    with pytest.raises(ValueError, match="Duplicate saved inventory member"):
        reconcile_saved_supplement_inventory(tmp_path)
    assert source.read_bytes() == original


@pytest.mark.parametrize("count", [True, 0.0, "0", 1, -1, None])
def test_reconciliation_refuses_invalid_saved_row_counts(
    tmp_path: Path, count: object
) -> None:
    root = adna_source_library_root(tmp_path)
    for name in (
        "paper_registry.json",
        "supplement_recovery_audit.json",
        "supplement_registry.json",
        "source_artifact_index.json",
    ):
        _save(root, name, [])
    source = root / "supplement_recovery_audit.json"
    source.write_text(
        json.dumps(
            {"schema_version": "saved-fixture.v1", "row_count": count, "rows": []}
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="row count differs"):
        reconcile_saved_supplement_inventory(tmp_path)
    source.write_text(
        '{"schema_version":"saved-fixture.v1","row_count":0,"rows":[]}',
        encoding="utf-8",
    )
    assert reconcile_saved_supplement_inventory(tmp_path)["recovery_doi_count"] == 0


@pytest.mark.parametrize("number", ["NaN", "1e400"])
def test_reconciliation_refuses_nonfinite_values_in_saved_inventory(
    tmp_path: Path, number: str
) -> None:
    root = adna_source_library_root(tmp_path)
    for name in (
        "paper_registry.json",
        "supplement_recovery_audit.json",
        "supplement_registry.json",
        "source_artifact_index.json",
    ):
        _save(root, name, [])
    (root / "paper_registry.json").write_text(
        '{"schema_version":"saved-fixture.v1","rows":[],"confidence":' + number + "}",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Nonfinite saved inventory"):
        reconcile_saved_supplement_inventory(tmp_path)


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


@pytest.mark.parametrize(
    "status", ["archived_and_parseable", "local_reference_staged_needs_repo_ingestion"]
)
def test_conflicting_recovery_presence_does_not_confirm_absence(
    tmp_path: Path, status: str
) -> None:
    registry = adna_source_library_root(tmp_path)
    doi = "10.1234/conflicting"
    _save(
        registry,
        "paper_registry.json",
        [
            {
                "paper_doi": doi,
                "supplementary_verification_status": "supplement_confirmed_absent",
            }
        ],
    )
    _save(
        registry,
        "supplement_recovery_audit.json",
        [
            {
                "paper_doi": doi,
                "recovery_status": status,
            }
        ],
    )
    _save(registry, "supplement_registry.json", [])
    _save(registry, "source_artifact_index.json", [])
    row = reconcile_saved_supplement_inventory(tmp_path)["rows"][0]
    assert row["absence_claim_conflicts_presence_status"] is True
    assert row["confirmed_no_supplements"] is False
    assert row["absence_claim_with_supplement_records"] is False


def test_unresolved_recovery_does_not_contradict_an_absence_claim(
    tmp_path: Path,
) -> None:
    registry = adna_source_library_root(tmp_path)
    doi = "10.1234/unresolved"
    _save(
        registry,
        "paper_registry.json",
        [
            {
                "paper_doi": doi,
                "supplementary_verification_status": "supplement_confirmed_absent",
            }
        ],
    )
    _save(
        registry,
        "supplement_recovery_audit.json",
        [
            {
                "paper_doi": doi,
                "recovery_status": "not_found_yet",
            }
        ],
    )
    _save(registry, "supplement_registry.json", [])
    _save(registry, "source_artifact_index.json", [])
    row = reconcile_saved_supplement_inventory(tmp_path)["rows"][0]
    assert row["absence_claim_conflicts_presence_status"] is False
    assert row["confirmed_no_supplements"] is True
