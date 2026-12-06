"""Exercise the ABB panel reader against changed evidence and arithmetic."""

from __future__ import annotations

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
