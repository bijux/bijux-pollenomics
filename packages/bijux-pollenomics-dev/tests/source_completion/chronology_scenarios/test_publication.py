"""Private chronology products retain unavailable states and complete schemas."""

from __future__ import annotations

from copy import deepcopy
import csv
from decimal import Decimal
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
from typing import Any, cast
from xml.etree import ElementTree as ET

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.chronology_scenarios import (
    publication,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.chronology_scenarios.decisions import (
    source_decisions,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use.purposes import (
    CHRONOLOGY_SCENARIOS,
)


def report() -> dict[str, Any]:
    return {
        "source_use_purpose": CHRONOLOGY_SCENARIOS,
        "source_point_endpoint_consensus": {
            "site_rows": [],
            "scope": "source points only",
        },
        "source_control_account": {
            "models": [],
            "controls": [],
            "unit_presence": [],
            "scope": "source reports only",
        },
        "synthetic_mixing_control": {
            "status": "synthetic_control_not_real_core_evidence"
        },
        "endpoint_support_witnesses": {
            "profiles": [],
            "transitions": [],
            "model_outcomes": [],
        },
        "physical_mixing_refusals": [],
        "catalogue_time_rule": {"assigned_samples_before": 2, "sample_rows": []},
        "joint_cover_direction_outer_bound": {
            "information": "unidentified",
            "allowed_direction_pairs": [],
        },
        "decisions": [
            {
                "dataset_id": "dataset",
                "site_id": "site",
                "collection_unit_id": "unit",
                "chronology_id": None,
                "status": "unidentified_or_unavailable_source_models",
                "source_sample_count": 2,
                "selection": "unresolved",
            }
        ],
        "memberships": [],
        "unbound_age_claims": [],
        "age_switches": [],
        "indicator_profiles": [],
        "site_alternatives": [],
        "paired_bounds": None,
        "assigned_source_site_outer_bounds": None,
        "refused_historical_profiles": [],
        "excluded_native_units": [
            {"collection_unit_id": "unit", "reason": "unidentified_source_model"}
        ],
        "conflicting_default_flags": [],
        "unresolved_default_type_datasets": [],
        "historical_endpoints": {"pairs": []},
        "summary": {"source_samples": 2},
        "open_land_direction_status": "unavailable_without_qualified_definition",
        "scope": "private conditional source points; no scientific admission",
    }


def capture() -> dict[str, Any]:
    return {
        "source_use_purpose": CHRONOLOGY_SCENARIOS,
        "counts": {
            "source_snapshot_id": "source",
            "source_inputs": [],
            "register_sha256": "a" * 64,
            "retained_screen_sha256": "b" * 64,
            "counts": {"samples": 2},
            "countries": {"SE": {"samples": 2}},
            "source_use": {
                "purpose": CHRONOLOGY_SCENARIOS,
                "authority_input_sha256": {},
            },
        },
        "age_authority": {"authorities": {}, "refusals": {}, "model_inventory": {}},
        "historical_lookup_sha256": "c" * 64,
        "historical_reference": {"status": "not_compared"},
    }


def test_decision_schema_preserves_fields_after_an_unavailable_first_row() -> None:
    pa = pytest.importorskip("pyarrow")
    pq = pytest.importorskip("pyarrow.parquet")
    rows = report()["decisions"] + [
        {
            "dataset_id": "another",
            "chronology_id": "model",
            "status": "conditional",
            "source_model_name": "Native model",
            "source_default": False,
            "control_count": 0,
            "sample_point_windows": 0,
            "additional_native_field": {"present": True, "value": None},
        }
    ]
    table = pq.read_table(pa.BufferReader(publication.decision_parquet(rows, {})))
    first, second = table.to_pylist()
    assert first["control_count"] is None and first["chronology_id"] is None
    assert second["source_model_name"] == "Native model"
    assert second["source_default"] is False and second["control_count"] == 0
    assert json.loads(second["source_record_json"])["additional_native_field"] == {
        "present": True,
        "value": None,
    }


def test_empty_tables_and_refused_units_remain_visible() -> None:
    pytest.importorskip("pyarrow")
    products = publication.build_products(
        report(), {"registered_frame": {}}, model_inventory={}
    )
    reader = csv.DictReader(io.StringIO(products["age-switches.csv"].decode()))
    assert reader.fieldnames is not None and "sample_id" in reader.fieldnames
    assert list(reader) == []
    witness = json.loads(products["assignment-witnesses.json"])
    assert witness["bounds"] is None
    assert witness["excluded_native_units"] == report()["excluded_native_units"]
    page = products["index.html"].decode()
    assert "not modeled LandClim OL/AL" in page
    assert "unidentified_or_unavailable_source_models" in page


def test_every_model_row_is_inside_the_svg_viewport() -> None:
    lines = [f"model {index}" for index in range(163)]
    svg = ET.fromstring(publication._lines_svg("models", "conditional only", lines))
    height = float(svg.attrib["viewBox"].split()[3])
    texts = list(svg.findall("{http://www.w3.org/2000/svg}text"))
    assert texts[-1].text == "model 162"
    assert max(float(node.attrib["y"]) for node in texts) < height


def test_changed_authority_before_attachment_refuses_publication(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "artifacts").mkdir()
    monkeypatch.setattr(subprocess, "check_output", lambda *a, **k: "d" * 40 + "\n")
    destination = tmp_path / "artifacts" / "review"

    def refuse() -> None:
        raise ValueError("authority changed")

    with pytest.raises(ValueError, match="authority changed"):
        publication._publish(
            tmp_path,
            destination,
            report(),
            capture(),
            ["source-command"],
            validate_source=refuse,
        )
    assert not (destination / "manifest.json").exists()


def test_private_release_checksums_and_permissions(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pytest.importorskip("pyarrow")
    (tmp_path / "artifacts").mkdir()
    monkeypatch.setattr(subprocess, "check_output", lambda *a, **k: "d" * 40 + "\n")
    destination = tmp_path / "artifacts" / "chronology-review"
    manifest = publication._publish(
        tmp_path,
        destination,
        report(),
        capture(),
        ["source-command"],
        validate_source=lambda: None,
    )
    assert destination.stat().st_mode & 0o077 == 0
    assert (destination / "manifest.json").stat().st_mode & 0o077 == 0
    for name, digest in manifest["product_sha256"].items():
        peer = destination / name
        assert sha256(peer.read_bytes()).hexdigest() == digest
        assert peer.stat().st_mode & 0o077 == 0
    assert manifest["public_release"] == "not authorized by this private publication"
    page = (destination / "index.html").read_text()
    for name in (*manifest["product_sha256"], "manifest.json"):
        if name != "index.html":
            assert f'href="{name}"' in page


def test_changed_directory_permissions_refuse_publication(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "artifacts").mkdir()
    monkeypatch.setattr(subprocess, "check_output", lambda *a, **k: "d" * 40 + "\n")
    destination = tmp_path / "artifacts" / "review"
    with pytest.raises(ValueError, match="directory is not private"):
        publication._publish(
            tmp_path,
            destination,
            report(),
            capture(),
            ["source-command"],
            validate_source=lambda: destination.chmod(0o755),
        )
    assert not (destination / "manifest.json").exists()


def test_parent_replacement_during_rendering_cannot_receive_private_peers(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pytest.importorskip("pyarrow")
    parent = tmp_path / "artifacts" / "chronology"
    parent.mkdir(parents=True)
    (parent / "essential").write_text("keep")
    survivor = parent.with_name("retained-chronology")
    monkeypatch.setattr(subprocess, "check_output", lambda *a, **k: "d" * 40 + "\n")
    build = publication.build_products

    def replace_parent(
        value: dict[str, Any],
        metadata: dict[str, Any],
        *,
        model_inventory: dict[str, Any],
    ) -> dict[str, bytes]:
        parent.rename(survivor)
        parent.mkdir()
        return build(value, metadata, model_inventory=model_inventory)

    monkeypatch.setattr(publication, "build_products", replace_parent)
    with pytest.raises(ValueError, match="parent changed"):
        publication._publish(
            tmp_path,
            parent / "review",
            report(),
            capture(),
            ["source-command"],
            validate_source=lambda: None,
        )
    assert (survivor / "essential").read_text() == "keep"
    assert list(parent.iterdir()) == []
    assert not (survivor / "review").exists()


def test_publication_requires_recheck_and_readback_rebuilds_peers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "artifacts").mkdir()
    monkeypatch.setattr(subprocess, "check_output", lambda *a, **k: "d" * 40 + "\n")
    monkeypatch.setattr(publication, "build_review", lambda _capture: report())
    monkeypatch.setattr(publication, "capture_scenarios", lambda *a, **k: capture())
    calls = []
    monkeypatch.setattr(
        publication, "verify_capture_inputs", lambda *a, **k: calls.append(a[0])
    )
    inputs = publication.ScenarioInputs(
        tmp_path,
        tmp_path,
        tmp_path,
        "a" * 64,
        tmp_path,
        tmp_path,
        tmp_path,
        "b" * 64,
        tmp_path,
        None,
        tmp_path,
        "c" * 64,
    )
    destination = tmp_path / "artifacts" / "review"
    with pytest.raises(TypeError, match="inputs"):
        publication.publish(tmp_path, destination, None, ["source-command"])  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="inputs"):
        publication.publish(
            tmp_path,
            destination,
            cast(publication.ScenarioInputs, lambda: capture()),
            ["source-command"],
        )
    assert not destination.exists()
    publication.publish(tmp_path, destination, inputs, ["source-command"])
    digest = sha256((destination / "manifest.json").read_bytes()).hexdigest()
    calls.clear()
    publication.verify(destination, digest, inputs=inputs)
    assert len(calls) == 2
    destination.chmod(0o755)
    with pytest.raises(ValueError, match="directory is not private"):
        publication.verify(destination, digest, inputs=inputs)
    destination.chmod(0o700)
    calls.clear()

    def change_mode_during_final_check(*args: Any, **_kwargs: Any) -> None:
        calls.append(args[0])
        if len(calls) == 2:
            destination.chmod(0o755)

    monkeypatch.setattr(
        publication, "verify_capture_inputs", change_mode_during_final_check
    )
    with pytest.raises(ValueError, match="directory is not private"):
        publication.verify(destination, digest, inputs=inputs)
    destination.chmod(0o700)
    monkeypatch.setattr(publication, "verify_capture_inputs", lambda *a, **k: None)
    changed = deepcopy(capture())
    changed["counts"]["source_snapshot_id"] = "other-source"
    monkeypatch.setattr(publication, "capture_scenarios", lambda *a, **k: changed)
    with pytest.raises(ValueError, match="independently authorized source"):
        publication.verify(destination, digest, inputs=inputs)
    monkeypatch.setattr(publication, "capture_scenarios", lambda *a, **k: capture())
    (destination / "sign-stability.svg").write_bytes(b"changed")
    with pytest.raises(ValueError, match="peer differs"):
        publication.verify(destination, digest, inputs=inputs)


def test_source_recheck_preserves_archive_refusal_and_detects_mutation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Evidence:
        def input_records(self) -> list[dict[str, str]]:
            return []

        def manifest(self) -> dict[str, str]:
            return {"source_snapshot_id": "source"}

    monkeypatch.setattr(publication, "read_neotoma_evidence", lambda *a: Evidence())
    value = capture()
    value["historical_reference"]["status"] = "not_compared_source_use_refused"
    pinned = tmp_path / "register"
    pinned.write_bytes(b"captured")
    pins = [(pinned, sha256(b"captured").hexdigest())]
    refused = tmp_path / "unread-private-archive"
    publication.verify_capture_inputs(value, tmp_path, tmp_path, pins, refused)
    assert not refused.exists()
    pinned.write_bytes(b"changed")
    with pytest.raises(ValueError, match="changed after capture"):
        publication.verify_capture_inputs(value, tmp_path, tmp_path, pins, refused)


def test_native_decimal_controls_are_lossless_and_nonfinite_values_refused() -> None:
    pytest.importorskip("pyarrow")
    token = "0.1000000000000000000000001"
    inventory = {
        "dataset": {"age": Decimal(token), "null": None, "zero": Decimal("0.00")}
    }
    products = publication.build_products(
        report(), {"registered_frame": {}}, model_inventory=inventory
    )
    retained = json.loads(products["native-model-inventory.json"])["dataset"]
    assert retained == {
        "age": {"decimal_token": token},
        "null": None,
        "zero": {"decimal_token": "0.00"},
    }
    for value in (Decimal("NaN"), Decimal("Infinity")):
        with pytest.raises(ValueError, match="Non-finite"):
            publication.build_products(
                report(), {"registered_frame": {}}, model_inventory={"age": value}
            )


def test_real_unidentified_model_shape_keeps_missing_metrics_unavailable() -> None:
    pytest.importorskip("pyarrow")
    sample = {
        "sample_id": "neotoma:sample:4",
        "dataset_id": "neotoma:dataset:3",
        "site_id": "neotoma:site:1",
        "collection_unit_id": "neotoma:collection-unit:2",
        "country_code": "SE",
    }
    inventory = {
        "neotoma:dataset:3": {
            "dataset_id": 3,
            "site_id": 1,
            "collection_unit_id": 2,
            "chronologies": {"present": False, "value": None},
        }
    }
    actual = source_decisions([sample], {sample["sample_id"]: []}, inventory)
    assert (
        actual["decisions"][0]["status"] == "unidentified_or_unavailable_source_models"
    )
    value = report()
    value["decisions"] = actual["decisions"]
    value["decisions"][0].pop("source_sample_count", None)
    products = publication.build_products(
        value, {"registered_frame": {}}, model_inventory=inventory
    )
    text = " ".join(ET.fromstring(products["alternative-counts.svg"]).itertext())
    assert "source samples unavailable" in text
    assert "point-window samples unavailable" in text
    assert "source samples 0" not in text
