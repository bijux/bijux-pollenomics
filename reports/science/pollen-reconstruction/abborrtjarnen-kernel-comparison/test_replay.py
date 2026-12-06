"""Check that the kernel comparison refuses changed support or arithmetic."""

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
INPUT_ROOT = Path(os.environ.get("BIJUX_KERNEL_INPUT_ROOT", HERE.parents[3]))


@pytest.fixture
def copied_reader(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    packet = tmp_path / "packet"
    shutil.copytree(HERE, packet, ignore=shutil.ignore_patterns("__pycache__"))
    spec = importlib.util.spec_from_file_location(
        "abb_kernel_replay", HERE / "replay.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "HERE", packet)
    return module


def test_changed_receiver_protocol_is_refused(copied_reader: ModuleType) -> None:
    path = copied_reader.HERE / "protocol.json"
    protocol = json.loads(path.read_bytes())
    protocol["receiver_radius_m"] = 49
    path.write_text(json.dumps(protocol))
    with pytest.raises(ValueError, match="evidence changed"):
        copied_reader.verify(INPUT_ROOT)


def test_changed_direct_gpm_is_refused(
    copied_reader: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = copied_reader._survival

    def wrong_speed(distance: Any, speed: float) -> Any:
        return original(distance, speed * 1.1)

    monkeypatch.setattr(copied_reader, "_survival", wrong_speed)
    with pytest.raises(ValueError, match="Kernel factor or overlap check differs"):
        copied_reader.verify(INPUT_ROOT)
