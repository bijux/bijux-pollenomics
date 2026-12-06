"""The opt-in forward profile is carried into frozen evidence and scoring."""

import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward import (
    geometry,
    producer,
    scoring,
    sources,
)
from bijux_pollenomics_lra.reconstruction.checked_two_taxon_forward import PROFILE

from .test_predictions import controlled_geometry
from .test_sources import controlled_inputs


def checked_run(monkeypatch: pytest.MonkeyPatch, root: Path) -> dict[str, Any]:
    loaded = controlled_inputs()
    monkeypatch.setattr(
        producer, "source_revision", lambda *_args, **_kwargs: "controlled-source"
    )
    monkeypatch.setattr(sources, "load_sources", lambda *_: loaded)
    monkeypatch.setattr(sources, "bound_inputs", lambda *_: ({}, {}))
    monkeypatch.setattr(producer, "require_absent_artifact_output", lambda _, p: p)
    monkeypatch.setattr(
        geometry,
        "geometry_inputs",
        lambda *_: [
            controlled_geometry(
                name,
                sorted(other for other in ("BOKE", "BUS", "SOLSOE83") if other != name),
            )
            for name in ("BOKE", "BUS", "SOLSOE83")
        ],
    )
    repository = Path(__file__).resolve().parents[6]
    return producer.publish(repository, root, root / "checked", forward_profile=PROFILE)


def test_checked_profile_flows_through_real_producer_and_scorer(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    result = checked_run(monkeypatch, tmp_path)
    packet = json.loads((tmp_path / "checked/prediction-freeze.json").read_bytes())
    assert packet["schema_version"] == "spatial-field-forward-predictions.v2"
    assert packet["forward_profile"]["id"] == PROFILE
    import hashlib

    source = (
        Path(__file__).resolve().parents[6] / packet["forward_profile"]["source_path"]
    )
    assert (
        packet["forward_profile"]["source_sha256"]
        == hashlib.sha256(source.read_bytes()).hexdigest()
    )
    assert result["schema_version"] == "spatial-field-forward-result.v2"
    assert result["forward_profile"] == packet["forward_profile"]
    assert len(packet["contexts"]) == 18
    assert len(result["scores"]) == 54
    assert result["untouched_validation_or_vegetation_accuracy_claim"] is False


def test_checked_reader_refuses_tampered_profile(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    result = checked_run(monkeypatch, tmp_path)
    path = tmp_path / "checked/prediction-freeze.json"
    packet = json.loads(path.read_bytes())
    expected = dict(packet["forward_profile"])
    packet["forward_profile"]["source_sha256"] = "0" * 64
    path.write_text(json.dumps(packet))
    with pytest.raises(ValueError, match="profile"):
        scoring.score_frozen(
            path, result["observations"], expected_forward_profile=expected
        )


@pytest.mark.parametrize("schema", ["spatial-field-forward-predictions.v1", "unknown"])
def test_checked_packet_cannot_be_downgraded_while_retaining_profile(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, schema: str
) -> None:
    result = checked_run(monkeypatch, tmp_path)
    path = tmp_path / "checked/prediction-freeze.json"
    packet = json.loads(path.read_bytes())
    packet["schema_version"] = schema
    path.write_text(json.dumps(packet))
    with pytest.raises(ValueError, match="profile|schema"):
        scoring.score_frozen(path, result["observations"])


def test_legacy_import_does_not_load_checked_source() -> None:
    import os
    import subprocess
    import sys

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys; from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward import producer; "
            "assert 'bijux_pollenomics_lra.reconstruction.checked_two_taxon_forward' not in sys.modules",
        ],
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def test_source_revision_includes_checked_implementation_only_for_checked_profile(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import subprocess

    repository = Path(__file__).resolve().parents[6]
    calls: list[list[str]] = []
    monkeypatch.setattr(subprocess, "check_output", lambda *_a, **_k: "revision\n")

    def capture(command: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append(command)
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(subprocess, "run", capture)
    source = "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/checked_two_taxon_forward.py"
    assert producer.source_revision(repository) == "revision"
    assert all(source not in call for call in calls)
    calls.clear()
    assert producer.source_revision(repository, checked_forward=True) == "revision"
    assert len(calls) == 2 and all(source in call for call in calls)


def test_checked_numeric_refusal_survives_freeze_and_scoring(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from bijux_pollenomics_lra.models.errors import ValidationError
    from bijux_pollenomics_lra.reconstruction import checked_two_taxon_forward as model

    def refuse(*_args: Any, **_kwargs: Any) -> float:
        raise ValidationError(
            "controlled numeric refusal", reason_code="checked_forward_unrepresentable"
        )

    monkeypatch.setattr(model, "_represented", refuse)
    result = checked_run(monkeypatch, tmp_path)
    packet = json.loads((tmp_path / "checked/prediction-freeze.json").read_bytes())
    assert len(packet["contexts"]) == 18
    assert len(result["scores"]) == 54
    refused = [row for row in result["scores"] if row["status"] == "refused_prediction"]
    assert len(refused) == 36
    assert all(
        row["reason_code"] == "checked_forward_unrepresentable" for row in refused
    )
    assert sum(row["status"] == "scored" for row in result["scores"]) == 18
    assert (
        sum(
            row["status"] == "refused_incomplete_cohort"
            for row in result["summaries"]["families"]
        )
        == 2
    )


def test_checked_reader_rejects_complete_profile_removal_when_binding_required(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    result = checked_run(monkeypatch, tmp_path)
    path = tmp_path / "checked/prediction-freeze.json"
    packet = json.loads(path.read_bytes())
    expected = dict(packet.pop("forward_profile"))
    packet["schema_version"] = "spatial-field-forward-predictions.v1"
    path.write_text(json.dumps(packet))
    with pytest.raises(ValueError, match="profile"):
        scoring.score_frozen(
            path, result["observations"], expected_forward_profile=expected
        )
