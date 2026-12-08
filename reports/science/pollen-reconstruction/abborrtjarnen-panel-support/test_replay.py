"""Exercise the ABB panel reader against changed evidence and arithmetic."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
from types import ModuleType
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
INPUT_ROOT = Path(os.environ.get("BIJUX_PANEL_INPUT_ROOT", HERE.parents[3]))


@pytest.fixture
def copied_reader(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    packet = tmp_path / "packet"
    shutil.copytree(HERE, packet, ignore=shutil.ignore_patterns("__pycache__"))
    spec = importlib.util.spec_from_file_location(
        "abb_panel_replay", HERE / "replay.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "HERE", packet)
    return module


def test_changed_window_evidence_is_refused(copied_reader: ModuleType) -> None:
    path = copied_reader.HERE / "windows.json"
    path.write_text(path.read_text() + " ")
    with pytest.raises(ValueError, match="ABB panel evidence changed"):
        copied_reader.verify(INPUT_ROOT)


def test_rehashed_heldout_score_change_is_refused(
    copied_reader: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = copied_reader.HERE / "heldout-scores.json"
    data = json.loads(path.read_text())
    data["folds"][0]["metrics"]["forward"]["hellinger"] += 0.1
    raw = json.dumps(data).encode()
    path.write_bytes(raw)
    monkeypatch.setattr(
        copied_reader, "HELDOUT_SCORES_SHA", hashlib.sha256(raw).hexdigest()
    )
    with pytest.raises(ValueError, match="held-out score differs"):
        copied_reader.verify(INPUT_ROOT)


def test_rehashed_fold_leakage_is_refused(
    copied_reader: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = copied_reader.HERE / "heldout-predictions.json"
    predictions = json.loads(path.read_text())
    predictions["folds"][0]["train"] = [predictions["folds"][0]["target"]]
    raw = json.dumps(predictions).encode()
    path.write_bytes(raw)
    digest = hashlib.sha256(raw).hexdigest()
    monkeypatch.setattr(copied_reader, "HELDOUT_PREDICTIONS_SHA", digest)
    scores_path = copied_reader.HERE / "heldout-scores.json"
    scores = json.loads(scores_path.read_text())
    scores["predictions_sha256"] = digest
    scores_raw = json.dumps(scores).encode()
    scores_path.write_bytes(scores_raw)
    monkeypatch.setattr(
        copied_reader, "HELDOUT_SCORES_SHA", hashlib.sha256(scores_raw).hexdigest()
    )
    with pytest.raises(ValueError, match="held-out fold membership differs"):
        copied_reader.verify(INPUT_ROOT)


def test_rehashed_prediction_axis_is_refused(
    copied_reader: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = copied_reader.HERE / "heldout-predictions.json"
    predictions = json.loads(path.read_text())
    predictions["folds"][0]["forward"] = [predictions["folds"][0]["forward"][0]]
    raw = json.dumps(predictions).encode()
    path.write_bytes(raw)
    digest = hashlib.sha256(raw).hexdigest()
    monkeypatch.setattr(copied_reader, "HELDOUT_PREDICTIONS_SHA", digest)
    scores_path = copied_reader.HERE / "heldout-scores.json"
    scores = json.loads(scores_path.read_text())
    scores["predictions_sha256"] = digest
    scores_raw = json.dumps(scores).encode()
    scores_path.write_bytes(scores_raw)
    monkeypatch.setattr(
        copied_reader, "HELDOUT_SCORES_SHA", hashlib.sha256(scores_raw).hexdigest()
    )
    with pytest.raises(ValueError, match="held-out prediction differs"):
        copied_reader.verify(INPUT_ROOT)


def test_wrong_scalar_closure_is_refused(
    copied_reader: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    def wrong_closure(*args: Any, **kwargs: Any) -> list[float]:
        return [0.0, 1.0]

    monkeypatch.setattr(copied_reader, "_decimal_cover", wrong_closure)
    with pytest.raises(ValueError, match="differs from scalar closure"):
        copied_reader.verify(INPUT_ROOT)


def test_wrong_native_source_is_refused(
    copied_reader: ModuleType, tmp_path: Path
) -> None:
    fake_root = tmp_path / "input"
    source = (
        fake_root / "data/neotoma/raw/neotoma_pollen_dataset_downloads/part-004.json"
    )
    source.parent.mkdir(parents=True)
    source.write_bytes(b"not the pinned native source")
    with pytest.raises(ValueError, match="Native pollen source changed"):
        copied_reader.verify(fake_root)


def test_changed_common_parameter_is_refused(copied_reader: ModuleType) -> None:
    two = json.loads(
        (INPUT_ROOT / copied_reader.TWO_PRODUCT / "request.json").read_bytes()
    )
    five = json.loads(
        (copied_reader.HERE / "five-panel-product/request.json").read_bytes()
    )
    two["parameters"][0]["ppe"] = 5.2
    with pytest.raises(ValueError, match="Common panel parameter differs"):
        copied_reader._check_parameters(INPUT_ROOT, two, five)


def test_changed_public_parameter_is_refused(copied_reader: ModuleType) -> None:
    two = json.loads(
        (INPUT_ROOT / copied_reader.TWO_PRODUCT / "request.json").read_bytes()
    )
    five = json.loads(
        (copied_reader.HERE / "five-panel-product/request.json").read_bytes()
    )
    five["parameters"][1]["fallspeed_m_s"] = 0.1
    with pytest.raises(ValueError, match="Literal parameter value differs"):
        copied_reader._check_parameters(INPUT_ROOT, two, five)


def test_ordered_replay_seals_each_fold_before_scoring(
    copied_reader: ModuleType, tmp_path: Path
) -> None:
    destination = tmp_path / "ordered"
    result = copied_reader.verify(INPUT_ROOT, ordered_output=destination)
    assert result["heldout_scores"] == 105
    seals = sorted(destination.glob("fold-*.json"))
    assert (destination / "seal-manifest.json").is_file()
    assert len(seals) == 105
    assert all("target_counts" not in json.loads(p.read_bytes()) for p in seals)


def test_altered_seal_refuses_before_target_resolution(
    copied_reader: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seal = tmp_path / "fold.json"
    original = Path.read_bytes
    calls: list[str] = []

    def altered(path: Path) -> bytes:
        body = original(path)
        return body + b" " if path == seal else body

    monkeypatch.setattr(Path, "read_bytes", altered)
    with pytest.raises(ValueError, match="Sealed prediction changed"):
        copied_reader._sealed_prediction(
            seal,
            {"target": 1, "forward": [0.25, 0.75]},
            lambda: calls.append("target") or [1, 2],
        )
    assert calls == []


def test_target_change_does_not_change_train_only_seal(
    copied_reader: ModuleType, tmp_path: Path
) -> None:
    payload = {"target": 1, "training_ids": [2], "forward": [0.25, 0.75]}
    first, first_target = copied_reader._sealed_prediction(
        tmp_path / "first.json", payload, lambda: [1, 2]
    )
    second, second_target = copied_reader._sealed_prediction(
        tmp_path / "second.json", payload, lambda: [9, 2]
    )
    assert first == second
    assert first_target != second_target
    assert (tmp_path / "first.json").read_bytes() == (
        tmp_path / "second.json"
    ).read_bytes()


def test_ordered_replay_refuses_rehashed_target_in_training(
    copied_reader: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = copied_reader.HERE / "heldout-predictions.json"
    predictions = json.loads(path.read_text())
    predictions["folds"][0]["train"] = [predictions["folds"][0]["target"]]
    raw = json.dumps(predictions).encode()
    path.write_bytes(raw)
    digest = hashlib.sha256(raw).hexdigest()
    monkeypatch.setattr(copied_reader, "HELDOUT_PREDICTIONS_SHA", digest)
    output = tmp_path / "ordered-leak"
    with pytest.raises(ValueError, match="held-out fold membership differs"):
        copied_reader.verify(INPUT_ROOT, ordered_output=output)
    assert list(output.iterdir()) == []


def test_ordered_output_refuses_parent_alias(
    copied_reader: ModuleType, tmp_path: Path
) -> None:
    alias = tmp_path / "alias"
    alias.symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(ValueError, match="parent must be an existing real directory"):
        copied_reader.verify(INPUT_ROOT, ordered_output=alias / "ordered")
    assert not (tmp_path / "ordered").exists()


def test_wrong_matching_seal_refuses_without_reading_target(
    copied_reader: ModuleType, tmp_path: Path
) -> None:
    path = tmp_path / "fold.json"
    path.write_text('{"target": 1}')
    called: list[str] = []
    with pytest.raises(ValueError, match="identity differs"):
        copied_reader._resolve_sealed_target(
            path,
            hashlib.sha256(path.read_bytes()).hexdigest(),
            {"target": 2},
            lambda: called.append("target") or [1, 2],
        )
    assert called == []


def test_all_folds_are_sealed_before_score_packet_opens(
    copied_reader: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    output = tmp_path / "ordered"
    original = copied_reader._read_bound
    opened: list[str] = []

    def checked(name: str, expected: str) -> Any:
        if name == "heldout-scores.json":
            assert len(list(output.glob("fold-*.json"))) == 105
            assert (output / "seal-manifest.json").is_file()
            opened.append(name)
        return original(name, expected)

    monkeypatch.setattr(copied_reader, "_read_bound", checked)
    result = copied_reader.verify(INPUT_ROOT, ordered_output=output)
    assert result["heldout_scores"] == 105
    assert opened


def test_replaced_fold_after_write_refuses_before_any_target_access(
    copied_reader: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    output = tmp_path / "ordered"
    original_seal = copied_reader._sealed_prediction
    original_resolve = copied_reader._resolve_sealed_target
    target_reads: list[str] = []

    def replace_after_write(path: Path, payload: dict[str, Any], resolve: Any) -> Any:
        value = original_seal(path, payload, resolve)
        if path.name == "fold-000.json":
            path.write_bytes(path.read_bytes() + b" ")
        return value

    def watch_resolver(path: Path, digest: str, expected: Any, resolve: Any) -> Any:
        def watch_target() -> Any:
            target_reads.append("target")
            return resolve()

        return original_resolve(path, digest, expected, watch_target)

    monkeypatch.setattr(copied_reader, "_sealed_prediction", replace_after_write)
    monkeypatch.setattr(copied_reader, "_resolve_sealed_target", watch_resolver)
    with pytest.raises(ValueError, match="Sealed prediction changed"):
        copied_reader.verify(INPUT_ROOT, ordered_output=output)
    assert target_reads == []
