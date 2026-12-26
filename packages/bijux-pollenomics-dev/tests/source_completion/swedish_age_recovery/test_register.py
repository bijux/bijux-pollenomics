"""The broader register and assigned Swedish screen remain source-bound frames."""

from hashlib import sha256
import json
from pathlib import Path
from typing import Any, cast

import pytest

from bijux_pollenomics.collection.sources.neotoma.source_evidence import NeotomaEvidence
from bijux_pollenomics_dev.source_completion.swedish_age_recovery import register
from bijux_pollenomics_dev.source_completion.swedish_age_recovery.review import (
    ChronologyRecoveryReview,
)
from bijux_pollenomics_dev.source_completion.swedish_age_recovery.source import (
    CapturedRecoveryReview,
)


def entity(kind: str, identity: int, country: str) -> dict[str, Any]:
    site = "site-" + country
    unit = "unit-" + country
    dataset = "dataset-" + country
    row: dict[str, Any] = {
        "entity_kind": kind,
        "site_id": site,
        "country_code": country,
    }
    if kind == "site":
        row.update(
            source_site_id=identity,
            source_name="Site " + country,
            source_geopolitical=[],
            country_decision_method=None,
            country_decision_status=None,
            country_ambiguity_reason=None,
            boundary_version=None,
        )
    if kind in {"collection_unit", "dataset", "sample"}:
        row["collection_unit_id"] = unit
    if kind in {"dataset", "sample"}:
        row.update(dataset_id=dataset, source_owner_disposition="accepted")
    if kind == "sample":
        row.update(
            sample_id="sample-" + country,
            screen_status="refused",
            lra_admission_status="refused",
            reason_codes=["no_sample_owned_comparable_typed_age"],
            owned_comparable_age_claim_ids=[],
        )
    return row


class SourceRow:
    def __init__(self, row: dict[str, Any]) -> None:
        self.row = row

    def payload(self) -> dict[str, Any]:
        return self.row


class Evidence:
    selected_owner_statuses = (
        ("dataset-SE", "accepted"),
        ("dataset-UNASSIGNED", "accepted"),
    )

    def __init__(self, rows: dict[str, list[dict[str, Any]]]) -> None:
        self.source = rows

    def rows(self, surface: str) -> list[SourceRow]:
        return [SourceRow(row) for row in self.source[surface]]

    def assert_unchanged(self) -> None:
        return None


def test_register_binding_reconciles_all_selected_source_members(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rows = [
        entity(kind, identity, country)
        for country, identity in [("SE", 1), ("UNASSIGNED", 2)]
        for kind in ("site", "collection_unit", "dataset", "sample")
    ]
    source_rows: dict[str, list[dict[str, Any]]] = {
        name: [] for name in ("sites", "collection_units", "datasets", "samples")
    }
    for row in rows:
        native = dict(row)
        if row["entity_kind"] == "site":
            native["source_payload"] = {"sitename": row["source_name"]}
        source_rows[
            {
                "site": "sites",
                "collection_unit": "collection_units",
                "dataset": "datasets",
                "sample": "samples",
            }[row["entity_kind"]]
        ].append(native)
    screen = tuple(row for row in rows if row["entity_kind"] == "sample")
    assigned = tuple(row for row in screen if row["country_code"] == "SE")
    captured = CapturedRecoveryReview(
        ChronologyRecoveryReview((), (), {}),
        (),
        assigned,
        screen,
        {"site-SE": "Site SE"},
        (),
        (),
        (),
        "snapshot",
        "raw",
        "relational",
        "screen",
        "legacy_unverified",
        0,
        cast(NeotomaEvidence, Evidence(source_rows)),
    )
    provenance = {
        "schema_version": "swedish-source-register.v2",
        "query_sha256": "a" * 64,
        "query_membership_sha256": "b" * 64,
        "availability_sha256": "c" * 64,
        "query_captured_at": "2026-01-01T00:00:00Z",
        "source_snapshot": "snapshot",
        "relational_manifest_sha256": "relational",
        "screen_sha256": "screen",
        "owner_evidence_status": "legacy_unverified",
        "unresolved_inventory_occurrences": 0,
    }

    class Schema:
        metadata = {b"bijux.source_register": json.dumps(provenance).encode()}

    class Table:
        schema = Schema()

        def to_pylist(self) -> list[dict[str, Any]]:
            return rows

    monkeypatch.setattr(register, "_load_register", lambda _: Table())
    path = tmp_path / "register.parquet"
    path.write_bytes(b"register")
    digest = sha256(b"register").hexdigest()
    result = register.bind_register(captured, path, digest)
    assert (
        result.total_registered_samples,
        result.assigned_swedish_samples,
        result.other_registered_samples,
    ) == (2, 1, 1)
    with pytest.raises(ValueError, match="expected identity"):
        register.bind_register(captured, path, "0" * 64)
    other_sample = next(
        row for row in rows if row.get("sample_id") == "sample-UNASSIGNED"
    )
    other_sample["dataset_id"] = "foreign"
    with pytest.raises(ValueError, match="source owner differs"):
        register.bind_register(captured, path, digest)
    other_sample["dataset_id"] = "dataset-UNASSIGNED"
    rows.remove(other_sample)
    with pytest.raises(ValueError, match="sample source roster differs"):
        register.bind_register(captured, path, digest)
    rows.append(other_sample)
    site = next(
        row
        for row in rows
        if row.get("site_id") == "site-SE" and row["entity_kind"] == "site"
    )
    site["source_name"] = "Wrong"
    with pytest.raises(ValueError, match="site differs"):
        register.bind_register(captured, path, digest)
    site["source_name"] = "Site SE"
    provenance["screen_sha256"] = "different"
    Schema.metadata = {b"bijux.source_register": json.dumps(provenance).encode()}
    with pytest.raises(ValueError, match="provenance differs"):
        register.bind_register(captured, path, digest)
