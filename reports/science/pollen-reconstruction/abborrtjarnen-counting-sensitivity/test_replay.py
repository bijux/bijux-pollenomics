"""Exercise the retained counting reader against changed evidence."""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import shutil
from types import ModuleType

import pytest

from bijux_pollenomics_lra.models.errors import ValidationError

HERE = Path(__file__).resolve().parent
INPUT_ROOT = Path(os.environ.get("BIJUX_COUNTING_INPUT_ROOT", HERE.parents[3]))


@pytest.fixture
def copied_reader(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    packet = tmp_path / "packet"
    shutil.copytree(HERE, packet, ignore=shutil.ignore_patterns("__pycache__"))
    spec = importlib.util.spec_from_file_location(
        "abb_counting_replay", HERE / "replay.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "HERE", packet)
    return module


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("delta_vs_exact_variance", 10.0),
        ("monte_carlo_mean_se", float("nan")),
        ("ppe_covariance", [[0.0]]),
        ("ppe_covariance", [[False, False], [False, False]]),
        ("scope", "posterior predictive uncertainty"),
    ],
)
def test_changed_summary_is_refused(
    copied_reader: ModuleType, field: str, value: object
) -> None:
    path = copied_reader.HERE / "summary.json"
    summary = json.loads(path.read_bytes())
    summary[field] = value
    path.write_text(json.dumps(summary))
    with pytest.raises(ValueError, match="Retained counting summary differs"):
        copied_reader.verify(INPUT_ROOT)


def test_changed_draw_bytes_are_refused(copied_reader: ModuleType) -> None:
    path = copied_reader.HERE / "draws.json"
    path.write_text(path.read_text() + " ")
    with pytest.raises(ValidationError, match="identity"):
        copied_reader.verify(INPUT_ROOT)
