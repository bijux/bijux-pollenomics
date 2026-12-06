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
