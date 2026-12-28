from __future__ import annotations

import copy
from pathlib import Path

import pytest

from bijux_pollenomics.collection.sources.neotoma import roundtrip
from bijux_pollenomics.collection.sources.neotoma.collection import (
    write_neotoma_download_archive,
)
from bijux_pollenomics.collection.sources.neotoma.materialization import (
    materialize_neotoma_relational_snapshot,
)
from bijux_pollenomics.collection.sources.neotoma.production import (
    load_validated_neotoma_raw_archive,
)
from bijux_pollenomics.collection.sources.neotoma.relational import (
    build_neotoma_relational_snapshot,
)
from bijux_pollenomics.collection.sources.neotoma.relational.diagnostics import (
    conflict_record,
)
from bijux_pollenomics.collection.sources.neotoma.roundtrip import (
    SURFACES,
    native_hierarchy,
    reconcile_hierarchy,
)
from bijux_pollenomics.evidence.sources.neotoma import (
    validate_neotoma_relational_materialization,
)
from tests.support.neotoma import download_row
from tests.support.neotoma.relational_shapes import mapping, nested, rows, tables


def test_native_roundtrip_detects_changed_datum_and_parent() -> None:
    raw = download_row()
    snapshot = build_neotoma_relational_snapshot(
        [raw], source_snapshot_id="sha256:fixture", build_id="fixture-build"
    )
    native = native_hierarchy([raw])
    assert reconcile_hierarchy(
        native, tables(snapshot, SURFACES), rows(snapshot["conflicts"])
    )["match"]

    changed = copy.deepcopy(snapshot)
    mapping(rows(changed["observations"])[0]["source_payload"])["value"] = 999
    result = reconcile_hierarchy(
        native, tables(changed, SURFACES), rows(changed["conflicts"])
    )
    assert nested(result, "surfaces", "observations")["missing_rows"] == 1
    assert nested(result, "surfaces", "observations")["unexpected_rows"] == 1

    changed = copy.deepcopy(snapshot)
    rows(changed["observations"])[0]["sample_id"] = "neotoma:sample:other"
    result = reconcile_hierarchy(
        native, tables(changed, SURFACES), rows(changed["conflicts"])
    )
    assert not nested(result, "surfaces", "observations")["match"]


def test_invalid_chronology_identity_retains_native_roundtrip() -> None:
    raw = download_row()
    unit = nested(raw, "site", "collectionunit")
    model = nested(rows(unit["chronologies"])[0], "chronology")
    model["chronologyid"] = {"bad": 1}
    rows(model["chroncontrols"])[0]["chroncontrolid"] = [1]
    unit["defaultchronology"] = {"bad": 1}
    rows(rows(nested(unit, "dataset")["samples"])[0]["ages"])[0]["chronologyid"] = {
        "bad": 1
    }
    snapshot = build_neotoma_relational_snapshot(
        [raw], source_snapshot_id="sha256:fixture", build_id="fixture-build"
    )
    assert reconcile_hierarchy(
        native_hierarchy([raw]), tables(snapshot, SURFACES), rows(snapshot["conflicts"])
    )["match"]


def _materialized_site_fixture(
    tmp_path: Path, *, conflict: bool
) -> tuple[Path, dict[str, object]]:
    dataset_ids = range(201, 210)
    downloads = [download_row(dataset_id) for dataset_id in dataset_ids]
    if conflict:
        mapping(downloads[1]["site"])["sitename"] = "Ageröd alternate name"
        mapping(downloads[2]["site"])["sitename"] = "Ageröd second alternative"
    dataset = nested(downloads[0], "site", "collectionunit", "dataset")
    sample = rows(dataset["samples"])[0]
    for field in ("datum", "ages"):
        occurrences = rows(sample[field])
        sample[field] = [*occurrences, copy.deepcopy(occurrences[0])]
    raw = tmp_path / "raw"
    raw.mkdir()
    manifest = write_neotoma_download_archive(
        raw,
        requested_dataset_ids=dataset_ids,
        downloaded_dataset_ids=dataset_ids,
        download_rows=downloads,
        rows_per_part=1,
    )
    reread, source_id = load_validated_neotoma_raw_archive(manifest.parent)
    assert reread == downloads
    snapshot = build_neotoma_relational_snapshot(
        reread, source_snapshot_id=source_id, build_id="roundtrip-fixture"
    )
    return manifest.parent, snapshot


@pytest.mark.parametrize("conflict", [False, True])
def test_materialized_native_site_variants_and_repetitions(
    tmp_path: Path, conflict: bool
) -> None:
    raw, snapshot = _materialized_site_fixture(tmp_path, conflict=conflict)
    relational = tmp_path / "relational"
    materialize_neotoma_relational_snapshot(relational, snapshot, rows_per_part=2)
    report = roundtrip.audit_neotoma_roundtrip(raw, relational)
    assert report["status"] == "complete"
    assert report["download_count"] == 9
    site = nested(report, "reconciliation", "surfaces", "sites")
    assert site["accepted_rows"] == 1
    assert site["raw_distinct_parent_payloads"] == (3 if conflict else 1)
    assert site["conflict_variant_rows"] == (3 if conflict else 0)
    assert site["missing_rows"] == site["unexpected_rows"] == 0
    semantic_conflicts = rows(snapshot["conflicts"])
    assert [row["conflict_kind"] for row in semantic_conflicts] == (
        ["site_payload_conflict"] if conflict else []
    )
    for surface in ("age_claims", "observations"):
        accounting = nested(report, "reconciliation", "surfaces", surface)
        assert accounting["raw_rows"] == accounting["accepted_rows"] == 19
        assert accounting["raw_distinct_parent_payloads"] == 18
        assert accounting["missing_rows"] == accounting["unexpected_rows"] == 0


@pytest.mark.parametrize("alteration", ["delete-variant", "wrong-owner"])
def test_materialized_conflict_cannot_hide_source_loss(
    tmp_path: Path, alteration: str
) -> None:
    raw, snapshot = _materialized_site_fixture(tmp_path, conflict=True)
    conflict = rows(snapshot["conflicts"])[0]
    canonical = rows(snapshot["sites"])[0]
    detail = mapping(conflict["detail"])
    variants = rows(detail["variants"])
    alternative = next(variant for variant in variants if variant != canonical)
    if alteration == "delete-variant":
        variants.remove(alternative)
    else:
        alternative["site_id"] = "neotoma:site:999"
    detail["variants"] = variants
    snapshot["conflicts"] = [
        conflict_record(
            str(conflict["conflict_kind"]), str(conflict["subject_id"]), detail
        )
    ]
    relational = tmp_path / "relational"
    materialize_neotoma_relational_snapshot(relational, snapshot, rows_per_part=2)
    if alteration == "wrong-owner":
        with pytest.raises(
            ValueError, match="Invalid retained native conflict variants"
        ):
            roundtrip.audit_neotoma_roundtrip(raw, relational)
    else:
        report = roundtrip.audit_neotoma_roundtrip(raw, relational)
        assert report["status"] == "refused"
        site = nested(report, "reconciliation", "surfaces", "sites")
        assert site["missing_rows"] == 1
        assert site["conflict_variant_rows"] == 2


def test_audit_refuses_conflict_part_changed_after_validation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw, snapshot = _materialized_site_fixture(tmp_path, conflict=True)
    relational = tmp_path / "relational"
    materialize_neotoma_relational_snapshot(relational, snapshot)

    def change_after_validation(root: Path) -> dict[str, object]:
        manifest = validate_neotoma_relational_materialization(root)
        part = root / "surfaces/conflicts/part-00001.json"
        part.write_bytes(part.read_bytes() + b" ")
        return manifest

    monkeypatch.setattr(
        roundtrip,
        "validate_neotoma_relational_materialization",
        change_after_validation,
    )
    with pytest.raises(ValueError, match="Validated Neotoma part changed"):
        roundtrip.audit_neotoma_roundtrip(raw, relational)
