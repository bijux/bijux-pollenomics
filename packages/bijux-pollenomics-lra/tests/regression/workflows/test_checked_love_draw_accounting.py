"""Check successful LOVE draw accounting and its serialized artifacts."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
from typing import Any

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.models.configuration import LoveConfig
from bijux_pollenomics_lra.reconstruction.composition import (
    LoveCoverDrawError,
    condition_love_cover,
)
from bijux_pollenomics_lra.resources.examples import load_love_example
from bijux_pollenomics_lra.workflows import local as local_workflow


def _invoke(checker: Path, value: object) -> tuple[int, bytes]:
    response = subprocess.run(
        [str(checker)],
        input=json.dumps(value).encode(),
        capture_output=True,
        timeout=15,
        check=False,
    )
    return response.returncode, response.stdout


def _axes(status: pd.DataFrame, accounting: pd.DataFrame, valid: pd.Series) -> None:
    """Keep the displayed ring columns, support flags and coordinates aligned."""
    names = [f"ring_{index + 1}" for index in range(len(valid))]
    assert status.columns.tolist() == names
    assert accounting["ring"].tolist() == names
    assert accounting["radius_m"].tolist() == valid.index.tolist()
    assert accounting["supported"].tolist() == valid.tolist()


def _verify(result: Any, destination: Path, checker: Path) -> list[dict[str, Any]]:
    status = result.auxiliary["cover_draw_status"]
    accounting = result.auxiliary["cover_draw_accounting"]
    valid = result.auxiliary["valid_ring"]
    assert isinstance(status, pd.DataFrame) and isinstance(accounting, pd.DataFrame)
    assert isinstance(valid, pd.Series)
    _axes(status, accounting, valid)
    with pytest.raises(AssertionError):
        _axes(status.iloc[:, ::-1], accounting, valid)
    with pytest.raises(AssertionError):
        changed = accounting.copy()
        changed.loc[0, "supported"] = not bool(changed.loc[0, "supported"])
        _axes(status, changed, valid)
    written = result.write(destination)
    disk_status = pd.read_csv(written / "aux_cover_draw_status.csv", index_col=0)
    disk_accounting = pd.read_csv(
        written / "aux_cover_draw_accounting.csv", index_col=0
    )
    pd.testing.assert_frame_equal(disk_status, status)
    pd.testing.assert_frame_equal(disk_accounting, accounting, check_names=False)
    manifest = json.loads((written / "run_manifest.json").read_bytes())
    assert manifest["parameters"]["cover_draw_accounting"] == accounting.to_dict(
        orient="records"
    )
    codes = {"valid": 0, "zero_positive_mass": 1, "unsupported": 2}
    checked = []
    for index in range(len(disk_accounting)):
        row = disk_accounting.iloc[index]
        payload = {
            "statuses": [
                codes[str(value)] for value in disk_status.iloc[:, index].tolist()
            ],
            "supported": bool(row["supported"]),
            "attempted": int(row["attempted"]),
            "valid": int(row["valid"]),
            "zero": int(row["zero_positive_mass"]),
            "nonfinite": int(row["nonfinite"]),
            "failed": int(row["failed"]),
        }
        assert _invoke(checker, payload) == (0, b"love-accounting-accepted\n")
        checked.append(payload)
    return checked


def test_actual_and_one_survivor_accounting(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    selected = os.environ.get("BIJUX_LRA_DRAW_ACCOUNTING_CHECKER")
    if selected is None:
        pytest.skip("Compiled LOVE draw-accounting checker was not selected")
    checker = Path(selected)
    local, regional, parameters, rings = load_love_example()
    config = LoveConfig(
        "analytical",
        "lake",
        300,
        12.9,
        10,
        repeats=3,
        stochastic=True,
        seed=17,
        retain_samples=True,
    )
    baseline = local_workflow.run_love(
        local, regional, parameters["ppes"], rings, config
    )
    _verify(baseline, tmp_path / "actual", checker)
    original = local_workflow.LOVEr  # type: ignore[attr-defined]

    def inject(*args: Any, **kwargs: Any) -> Any:
        raw = original(*args, **kwargs)
        ring = int(np.flatnonzero(raw["valid_ring"].to_numpy())[0])
        raw["samples"][:, ring, :] = 0
        raw["samples"][0, ring, :3] = [70, 35, -5]
        return raw

    monkeypatch.setattr(local_workflow, "LOVEr", inject)
    result = local_workflow.run_love(local, regional, parameters["ppes"], rings, config)
    rows = _verify(result, tmp_path / "one-survivor", checker)
    ring = int(np.flatnonzero(result.auxiliary["valid_ring"].to_numpy())[0])
    assert rows[ring]["statuses"] == [0, 1, 1]
    assert (rows[ring]["attempted"], rows[ring]["valid"], rows[ring]["failed"]) == (
        3,
        1,
        2,
    )
    covariance = result.auxiliary["cover_draw_covariance"]
    cells = covariance[covariance["ring"] == f"ring_{ring + 1}"]
    assert (cells["covariance_status"] == "insufficient_draws").all()
    assert cells["covariance"].isna().all()
    for bad in (
        {**rows[ring], "valid": 2},
        {**rows[ring], "attempted": 2},
        {**rows[ring], "failed": 1},
        {**rows[ring], "supported": False},
        {**rows[ring], "statuses": [0, 3, 1]},
        {**rows[ring], "statuses": [1, 1, 1], "valid": 0, "zero": 3, "failed": 3},
        {**rows[ring], "statuses": [0, 1]},
        {"statuses": [0]},
    ):
        assert _invoke(checker, bad) == (1, b"rejected\n")


def test_exceptional_draws_remain_refusals() -> None:
    for values, status in (
        ([float("nan"), 1.0], "nonfinite"),
        ([5e307, 5e-101], "support_unresolved"),
        ([-1.0, 0.0], "zero_positive_mass"),
    ):
        with pytest.raises(LoveCoverDrawError) as failure:
            condition_love_cover(np.array([[values]]), np.array([True]))
        assert failure.value.draw_status[0, 0] == status
