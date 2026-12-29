"""Registered control capture respects source-use and native-owner boundaries."""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.neotoma import (
    dating_control_capture as capture,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use.neotoma_chronology import (
    _materialize_checked,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use.purposes import (
    DATING_CONTROL_LINEAGE,
)


class _Row:
    def __init__(self, value: dict[str, Any]) -> None:
        self.value = value

    def payload(self) -> dict[str, Any]:
        return self.value


def _fixture(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[dict[str, Any], dict[str, Any]]:
    pa = pytest.importorskip("pyarrow")
    pq = pytest.importorskip("pyarrow.parquet")
    from bijux_pollenomics_dev.source_completion.swedish_register import coverage

    manifest = {"source_snapshot_id": "sha256:" + "a" * 64, "build_id": "source-build"}
    manifest_bytes = json.dumps(manifest).encode()
    owners = [
        {
            "sample_id": f"neotoma:sample:{29 + i}",
            "dataset_id": f"neotoma:dataset:{i}",
            "collection_unit_id": f"neotoma:collection-unit:{19 + i}",
            "site_id": f"neotoma:site:{9 + i}",
            "country_code": "SE",
            "screen_status": "candidate",
            "source_owner_disposition": "unverified",
        }
        for i in (1, 2)
    ]
    rows = [
        {**row, "entity_kind": kind}
        for kind in ("site", "dataset", "sample")
        for row in owners
    ]
    register = tmp_path / "register.parquet"
    pq.write_table(pa.Table.from_pylist(rows), register)
    screen = {
        "source_snapshot_id": manifest["source_snapshot_id"],
        "normalized_build_id": "source-build",
        "normalized_manifest_sha256": sha256(manifest_bytes).hexdigest(),
        "sample_decisions": owners,
    }
    screen_bytes = json.dumps(screen).encode()
    screen_path = tmp_path / "screen.json"
    screen_path.write_bytes(screen_bytes)
    provenance = {
        "schema_version": "swedish-source-register.v2",
        "source_snapshot": manifest["source_snapshot_id"],
        "relational_manifest_sha256": sha256(manifest_bytes).hexdigest(),
        "screen_sha256": sha256(screen_bytes).hexdigest(),
        "owner_evidence_status": "legacy_unverified",
        "unresolved_inventory_occurrences": 0,
    }
    monkeypatch.setattr(coverage, "coverage", lambda _table: {"provenance": provenance})
    native = [
        {
            **row,
            "source_depth": 1,
            "source_thickness": None,
            "source_analysis_unit_id": None,
            "source_payload": {"depth": 1},
        }
        for row in owners
    ]

    class Evidence:
        owner_evidence_status = "legacy_unverified"
        unresolved_inventory_occurrences = 0
        selected_owner_statuses: tuple[tuple[str, str], ...] = ()

        def __init__(self) -> None:
            self.manifest_bytes = manifest_bytes

        def rows(self, surface: str) -> list[_Row]:
            return [_Row(row) for row in (native if surface == "samples" else owners)]

        def manifest(self) -> dict[str, str]:
            return manifest

        def input_records(self) -> list[object]:
            return []

        def assert_unchanged(self) -> None:
            pass

    evidence = Evidence()
    monkeypatch.setattr(capture, "read_neotoma_evidence", lambda *_args: evidence)
    policy, receipt = tmp_path / "policy", tmp_path / "receipt"
    policy.write_bytes(b"synthetic policy")
    receipt.write_bytes(b"synthetic receipt")
    public, historical = tmp_path / "public", tmp_path / "historical"
    public.mkdir()
    historical.mkdir()
    body = json.dumps(
        {
            "status": "success",
            "data": [
                {
                    "site": {
                        "siteid": 10,
                        "collectionunit": {
                            "collectionunitid": 20,
                            "chronologies": [
                                {"chronology": {"chronologyid": 3, "chroncontrols": []}}
                            ],
                            "dataset": {
                                "datasetid": 1,
                                "samples": [{"sampleid": 30, "depth": 1, "ages": []}],
                            },
                        },
                    }
                }
            ],
        }
    ).encode()
    (public / "1.json").write_bytes(body)
    result = _materialize_checked(
        1,
        (30,),
        body,
        manifest["source_snapshot_id"],
        "b" * 64,
        (),
        {},
        None,
        DATING_CONTROL_LINEAGE,
        include_default_reference=False,
    )
    state: dict[str, Any] = {
        "owners": owners,
        "native": native,
        "result": result,
        "policy": policy,
    }

    def grant(
        _evidence: object, targets: dict[int, tuple[int, ...]], **kwargs: Any
    ) -> tuple[dict[int, Any], dict[int, str]]:
        assert targets == {1: (30,), 2: (31,)}
        assert kwargs["purpose"] == DATING_CONTROL_LINEAGE
        return {1: state["result"]}, {2: "review_decision_or_condition_refused"}

    monkeypatch.setattr(capture, "materialize_selected_chronology", grant)
    args = {
        "raw_root": tmp_path / "raw",
        "normalized_root": tmp_path / "normalized",
        "register": register,
        "register_sha256": sha256(register.read_bytes()).hexdigest(),
        "retained_screen": screen_path,
        "policy": policy,
        "capture_receipt": receipt,
        "trusted_capture_sha256": "b" * 64,
        "public_responses": public,
        "historical_records": historical,
    }
    return args, state


def test_refused_owner_has_no_control_payload_and_roster_is_accounted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    args, _state = _fixture(tmp_path, monkeypatch)
    result = capture.capture_dating_graph(**args)
    assert result["registered_datasets"] == result["registered_samples"] == 2
    assert set(result["authorities"]) == {"1"}
    assert result["refusals"] == {"2": "review_decision_or_condition_refused"}
    assert [row["dataset_id"] for row in result["graph"]["datasets"]] == [1]
    assert (
        result["graph"]["source_authorization"]
        == "not_established_by_this_transformation"
    )


def test_changed_source_support_is_refused_even_with_authorized_projection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    args, state = _fixture(tmp_path, monkeypatch)
    state["native"][0]["source_depth"] = 9
    state["native"][0]["source_payload"]["depth"] = 9
    with pytest.raises(ValueError, match="support differs"):
        capture.capture_dating_graph(**args)


def test_missing_registered_sample_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    args, state = _fixture(tmp_path, monkeypatch)
    state["native"].pop()
    with pytest.raises(ValueError, match="sample roster differs"):
        capture.capture_dating_graph(**args)


def test_native_sample_omitted_from_register_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    args, state = _fixture(tmp_path, monkeypatch)
    extra = dict(state["native"][0])
    extra["sample_id"] = "neotoma:sample:99"
    state["native"].append(extra)
    with pytest.raises(ValueError, match="omits a native sample"):
        capture.capture_dating_graph(**args)


def test_registered_dataset_cannot_change_its_native_owner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    args, state = _fixture(tmp_path, monkeypatch)
    state["owners"][0]["collection_unit_id"] = "neotoma:collection-unit:999"
    with pytest.raises(ValueError, match="differs from its source owner"):
        capture.capture_dating_graph(**args)


def test_changed_authority_input_is_refused_after_materialization(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    args, state = _fixture(tmp_path, monkeypatch)
    original = vars(capture)["materialize_selected_chronology"]

    def mutate(*values: Any, **kwargs: Any) -> Any:
        result = original(*values, **kwargs)
        state["policy"].write_bytes(b"changed policy")
        return result

    monkeypatch.setattr(capture, "materialize_selected_chronology", mutate)
    with pytest.raises(ValueError, match="source-use input changed"):
        capture.capture_dating_graph(**args)
