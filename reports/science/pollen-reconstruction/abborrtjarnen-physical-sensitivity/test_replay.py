"""Exercise identity and actual-consumer refusals for ABB sensitivity."""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import shutil
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("BIJUX_PHYSICAL_INPUT_ROOT", HERE.parents[3]))


@pytest.fixture
def reader(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    packet = tmp_path / "packet"
    shutil.copytree(HERE, packet, ignore=shutil.ignore_patterns("__pycache__"))
    spec = importlib.util.spec_from_file_location(
        "abb_physical_replay", HERE / "replay.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "HERE", packet)
    return module


def test_changed_protocol_is_refused(reader: ModuleType) -> None:
    path = reader.HERE / "protocol.json"
    payload = json.loads(path.read_bytes())
    payload["wind_m_s"] = [2, 3, 5]
    path.write_text(json.dumps(payload))
    with pytest.raises(ValueError, match="Evidence identity mismatch"):
        reader.replay(ROOT)


def test_changed_kernel_is_refused(
    reader: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = reader.circular_receiver_annulus

    def altered(**kwargs: Any) -> SimpleNamespace:
        return SimpleNamespace(factor=original(**kwargs).factor * 1.01)

    monkeypatch.setattr(reader, "circular_receiver_annulus", altered)
    with pytest.raises(ValueError, match="Scenario mismatch"):
        reader.replay(ROOT)


@pytest.mark.parametrize(
    "field",
    [
        "gradient",
        "finite_difference_gradient",
        "maximum_gradient_difference",
        "betula_delta_percentage_points",
    ],
)
def test_changed_derived_scenario_is_refused(
    reader: ModuleType, monkeypatch: pytest.MonkeyPatch, field: str
) -> None:
    original = reader.bound

    def modified(path: Path, expected: str) -> dict[str, Any]:
        value: dict[str, Any] = original(path, expected)
        if path.name == "result.json":
            row = value["rows"][0]
            if isinstance(row[field], list):
                row[field][0] = "1"
            else:
                row[field] = 1.0
        return value

    monkeypatch.setattr(reader, "bound", modified)
    with pytest.raises(ValueError, match="Scenario derived field mismatch"):
        reader.replay(ROOT)


def test_changed_historical_gap_is_refused(
    reader: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = reader.bound

    def modified(path: Path, expected: str) -> dict[str, Any]:
        value: dict[str, Any] = original(path, expected)
        if path.name == "historical-comparison.json":
            value["comparisons"][0]["max_cover_difference"] = 0.1
        return value

    monkeypatch.setattr(reader, "bound", modified)
    with pytest.raises(ValueError, match="Historical comparison gap differs"):
        reader.replay(ROOT)
