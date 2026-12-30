"""Empty SEAD site cohorts keep truthful country and source-key denominators."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict, replace
from datetime import UTC, datetime
import hashlib
import json
from pathlib import Path
import shutil
from unittest.mock import patch

import pytest

from bijux_pollenomics.analysis.lra.materialization.sead.reading import (
    read_sead_evidence,
)
from bijux_pollenomics.collection.sources.sead.acquisition.admission import (
    SeadAdmissionExpectedIdentity,
    materialize_sead_full_evidence_admission,
)
from bijux_pollenomics.collection.sources.sead.acquisition.scoped import (
    acquire_full_evidence_sead_relations,
)
from bijux_pollenomics.collection.sources.sead.evidence.bundle import (
    build_sead_source_native_evidence_bundle,
    validate_sead_source_native_evidence_materialization,
    write_sead_source_native_evidence_bundle,
)
from bijux_pollenomics.collection.sources.sead.evidence.bundle import (
    publication as evidence_publication,
)
from bijux_pollenomics.collection.sources.sead.evidence.bundle.serialization import (
    _canonical_bytes,
    _stable_id,
)
from bijux_pollenomics.collection.sources.sead.evidence.source_keys import (
    validate_sead_source_key_ledger,
    validate_sead_source_key_ledger_against_acquisition,
)
from bijux_pollenomics.collection.sources.sead.evidence.source_keys.serialization import (
    canonical_sha256,
)
from bijux_pollenomics.collection.spatial import decide_country_attribution
from tests.unit.collection.sources.sead.acquisition.test_admission.fixtures.builder import (
    _write_fixture,
)
from tests.unit.collection.sources.sead.acquisition.test_admission.fixtures.receipts import (
    _query_receipt,
)


@pytest.mark.parametrize("with_unassigned", [False, True])
def test_empty_acquisition_admission_and_source_ledger_reconcile(
    tmp_path: Path, with_unassigned: bool
) -> None:
    _, decisions_path = _write_fixture(tmp_path)
    decisions = json.loads(decisions_path.read_bytes())
    original_receipt = decisions["preflight_receipt"]
    authority = decisions["boundary_authority"]
    site_rows: list[dict[str, object]] = []
    decision_rows: list[dict[str, object]] = []
    if with_unassigned:
        site_rows = [dict.fromkeys(original_receipt["parameters"][0][1].split(","))]
        site_rows[0].update(
            site_id=1,
            site_name="outside boundaries",
            site_uuid="00000000-0000-4000-8000-000000000001",
            latitude_dd=58.0,
            longitude_dd=17.0,
        )
        boundaries = {
            country: json.loads(
                (
                    tmp_path / "boundaries" / "raw" / f"{country.lower()}.geojson"
                ).read_bytes()
            )
            for country in ("Sweden", "Norway", "Finland", "Denmark")
        }
        country_decision = decide_country_attribution(
            17.0,
            58.0,
            boundaries,
            boundary_artifact_digest=authority["artifact_digest"],
            boundary_version="natural-earth:" + authority["version"],
        )
        assert country_decision.decision_status == "unassigned"
        decision_rows = [
            {
                "site_id": 1,
                "site_uuid": site_rows[0]["site_uuid"],
                "latitude_dd": 58.0,
                "longitude_dd": 17.0,
                "governed_country_code": "UNASSIGNED",
                "decision": asdict(country_decision),
            }
        ]
    decisions["preflight_receipt"] = _query_receipt(
        "tbl_sites",
        rows=site_rows,
        spatial_scope=original_receipt["spatial_scope"],
        parameters=original_receipt["parameters"],
        max_pages=100,
    )
    decisions.update(
        bbox_site_count=len(site_rows),
        country_counts={
            code: int(with_unassigned and code == "UNASSIGNED")
            for code in ("SE", "DK", "NO", "FI", "UNASSIGNED")
        },
        decision_method_counts={"no_boundary_containment": 1}
        if with_unassigned
        else {},
        decision_status_counts={"unassigned": 1} if with_unassigned else {},
        decisions=decision_rows,
    )
    decisions_path.write_text(
        json.dumps(decisions, sort_keys=True, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )
    run_id = "full-evidence-empty"
    parent_id = decisions["run_id"]
    acquired = acquire_full_evidence_sead_relations(
        (tmp_path / "empty-capture").resolve(),
        bbox=tuple(decisions["bbox"]),
        governed_country_by_site_id={1: "UNASSIGNED"} if with_unassigned else {},
        country_assignment_id=authority["authority_id"],
        scope_id=decisions["input_id"],
        run_id=run_id,
        parent_run_id=parent_id,
        build_id=decisions["build_id"],
        fetch_json_fn=lambda endpoint, **kwargs: (
            site_rows
            if endpoint.endswith("/tbl_sites")
            and kwargs["headers"]["Range"].startswith("0-")
            else []
        ),
        clock=lambda: datetime(2026, 9, 5, 12, 0, tzinfo=UTC),
        sleep_fn=lambda _: None,
    )
    snapshot = acquired.manifest_path.parent.resolve()
    decisions_sha = hashlib.sha256(decisions_path.read_bytes()).hexdigest()
    parent = tmp_path / "parent-admission.json"
    parent.write_text(
        json.dumps(
            {
                "schema_version": "sead-acquisition-admission.v1",
                "source_family": "sead",
                "run_id": parent_id,
                "copied_files": [
                    {"path": "country-decisions.json", "sha256": decisions_sha}
                ],
            },
            sort_keys=True,
            separators=(",", ":"),
        )
        + "\n",
        encoding="utf-8",
    )
    expected = SeadAdmissionExpectedIdentity(
        scope_id=decisions["input_id"],
        run_id=run_id,
        parent_run_id=parent_id,
        build_id=decisions["build_id"],
        country_authority_id=authority["authority_id"],
        country_authority_artifact_digest=authority["artifact_digest"],
        country_authority_root=(tmp_path / "boundaries").resolve(),
        bbox_payload_sha256=decisions["preflight_receipt"]["content_sha256"],
        acquisition_manifest_sha256=hashlib.sha256(
            (snapshot / "manifest.json").read_bytes()
        ).hexdigest(),
        country_decisions_sha256=decisions_sha,
        parent_admission_sha256=hashlib.sha256(parent.read_bytes()).hexdigest(),
    )
    admitted = materialize_sead_full_evidence_admission(
        snapshot,
        country_decisions_path=decisions_path,
        parent_admission_path=parent,
        output_root=(tmp_path / "empty-admitted").resolve(),
        expected_identity=expected,
    )
    bundle = build_sead_source_native_evidence_bundle(
        admitted.output_root, expected_identity=expected
    )
    ledger = bundle["source_key_ledger.json"]
    validate_sead_source_key_ledger(ledger)
    validate_sead_source_key_ledger_against_acquisition(
        ledger, admitted.output_root, expected_identity=expected
    )
    assert ledger["source_row_count"] == 0
    assert ledger["empty_table_count"] == 61
    assert ledger["site_country_bindings"]["assignment_methods"] == []
    single_root = tmp_path / "single-evidence"
    write_sead_source_native_evidence_bundle(
        admitted.output_root, single_root, expected_identity=expected
    )
    single = validate_sead_source_native_evidence_materialization(single_root)
    read_sead_evidence(admitted.output_root, single_root, expected_identity=expected)
    assert not single["multipart_documents"]
    wrong_parent_root = tmp_path / "wrong-parent-evidence"
    shutil.copytree(single_root, wrong_parent_root)
    wrong_manifest = deepcopy(single)
    wrong_manifest["parent_admission_sha256"] = "f" * 64
    contents: dict[str, bytes] = {}
    for record in wrong_manifest["files"]:
        path = wrong_parent_root / record["path"]
        document = json.loads(path.read_bytes())
        if "parent_admission_sha256" in document:
            document["parent_admission_sha256"] = "f" * 64
        content = _canonical_bytes(document)
        path.write_bytes(content)
        record["byte_count"] = len(content)
        record["sha256"] = hashlib.sha256(content).hexdigest()
        contents[record["path"]] = content
    wrong_manifest["file_set_sha256"] = _stable_id(
        "sead-evidence-files",
        *(
            f"{name}:{hashlib.sha256(content).hexdigest()}:{len(content)}"
            for name, content in sorted(contents.items())
        ),
    ).removeprefix("sead-evidence-files:")
    (wrong_parent_root / "evidence_materialization_manifest.json").write_bytes(
        _canonical_bytes(wrong_manifest)
    )
    validate_sead_source_native_evidence_materialization(wrong_parent_root)
    with pytest.raises(
        ValueError, match="raw projection differs from normalized metadata"
    ):
        read_sead_evidence(
            admitted.output_root, wrong_parent_root, expected_identity=expected
        )
    with (
        patch.object(evidence_publication, "_MAX_GOVERNED_FILE_BYTES", 16384),
        patch.object(evidence_publication, "_PART_TARGET_BYTES", 6144),
    ):
        multipart_root = tmp_path / "multipart-evidence"
        paths = write_sead_source_native_evidence_bundle(
            admitted.output_root, multipart_root, expected_identity=expected
        )
        multipart = validate_sead_source_native_evidence_materialization(multipart_root)
        read_sead_evidence(
            admitted.output_root, multipart_root, expected_identity=expected
        )
        assert multipart["multipart_documents"]
        for field in (
            "source_table_count",
            "source_key_count",
            "source_key_range_count",
            "empty_source_table_count",
            "source_key_set_sha256",
            "source_key_table_contract_sha256",
            "site_country_binding_sha256",
        ):
            assert single[field] == multipart[field]
        unreferenced = multipart_root / "unreferenced.json"
        unreferenced.write_text("{}\n", encoding="utf-8")
        with pytest.raises((ValueError, TypeError)):
            validate_sead_source_native_evidence_materialization(multipart_root)
        unreferenced.unlink()
        part = next(path for path in paths if path.parent != multipart_root)
        part.write_bytes(part.read_bytes()[:-1])
        with pytest.raises((ValueError, TypeError)):
            validate_sead_source_native_evidence_materialization(multipart_root)
    with pytest.raises(ValueError):
        build_sead_source_native_evidence_bundle(
            admitted.output_root,
            expected_identity=replace(expected, parent_admission_sha256="f" * 64),
        )
    assert ledger["country_binding_accountability"]["decision_status_counts"] == (
        {"unassigned": 1} if with_unassigned else {}
    )
    legacy = deepcopy(ledger)
    legacy["country_binding_accountability"]["decision_status_counts"]["assigned"] = 0
    validate_sead_source_key_ledger(legacy)

    invented = deepcopy(ledger)
    invented["site_country_bindings"]["assignment_methods"] = ["invented"]
    invented["site_country_binding_sha256"] = canonical_sha256(
        invented["site_country_bindings"]
    )
    with pytest.raises(ValueError, match="assignment methods"):
        validate_sead_source_key_ledger(invented)

    invalid_status = deepcopy(ledger)
    invalid_status["country_binding_accountability"]["decision_status_counts"][
        "assigned"
    ] = 1
    with pytest.raises(ValueError, match="status counts"):
        validate_sead_source_key_ledger(invalid_status)


def test_opaque_admitted_uuid_is_refined_at_ledger_boundary() -> None:
    from bijux_pollenomics.collection.sources.sead.acquisition.admission.validation.countries import (
        _validate_site_rows,
    )
    from bijux_pollenomics.collection.sources.sead.evidence.source_keys.identities import (
        canonical_site_uuid,
    )

    _validate_site_rows([{"site_uuid": "opaque-source-value"}])
    with pytest.raises(ValueError, match="canonical"):
        canonical_site_uuid("opaque-source-value")
