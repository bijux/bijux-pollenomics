"""Check the actual analytical LOVE ring gate against exact represented values."""

from __future__ import annotations

import csv
from dataclasses import replace
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import subprocess
from typing import Any
import warnings

import pandas as pd
import pytest

from bijux_pollenomics_lra.models.configuration import LoveConfig
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.resources.examples import load_love_example
from bijux_pollenomics_lra.workflows import local as local_workflow


def _invoke(checker: Path, request: object) -> tuple[int, bytes]:
    response = subprocess.run(
        [str(checker)],
        input=json.dumps(request).encode(),
        capture_output=True,
        timeout=15,
        check=False,
    )
    return response.returncode, response.stdout


def _check_status_axis(
    valid: pd.Series, status: pd.DataFrame, coordinates: list[float], taxa: list[str]
) -> None:
    """Keep each serialized taxon status attached to the checked ring flag."""
    assert valid.index.equals(status.index)
    assert valid.index.tolist() == coordinates
    assert status.columns.tolist() == taxa
    for index, supported in enumerate(valid):
        assert all(
            (entry == "basin_mask") == (not bool(supported))
            for entry in status.iloc[index]
        )


def test_real_love_ring_gate_and_serialized_status(tmp_path: Path) -> None:
    selected = os.environ.get("BIJUX_LRA_RING_GATE_CHECKER")
    if selected is None:
        pytest.skip("Compiled ring gate checker was not selected")
    checker = Path(selected)
    local, regional, params, rings = load_love_example()
    config = LoveConfig(
        "analytical",
        "lake",
        300,
        12.9,
        10,
        repeats=2,
        stochastic=False,
        analytical_cover_policy="source-raw",
    )
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="All-NaN slice encountered")
        result = local_workflow.run_love(local, regional, params["ppes"], rings, config)
    valid = result.auxiliary["valid_ring"]
    status = result.auxiliary["raw_mean_cell_status"]
    assert isinstance(valid, pd.Series) and isinstance(status, pd.DataFrame)
    _check_status_axis(
        valid, status, rings["mean"].iloc[:10].tolist(), local.columns[1:].tolist()
    )
    with pytest.raises(AssertionError):
        _check_status_axis(
            valid,
            status.iloc[::-1],
            rings["mean"].iloc[:10].tolist(),
            local.columns[1:].tolist(),
        )
    altered_status = status.copy()
    altered_status.iloc[0, 0] = "finite_nonnegative"
    with pytest.raises(AssertionError):
        _check_status_axis(
            valid,
            altered_status,
            rings["mean"].iloc[:10].tolist(),
            local.columns[1:].tolist(),
        )
    assert valid.tolist() == [False] * 7 + [True] * 3
    assert int((status == "basin_mask").to_numpy().sum()) == 70
    threshold = Fraction.from_float(float(config.local_basin_diameter_m / 2))
    for index, inner_value in enumerate(rings["inner"].iloc[:10]):
        inner = Fraction.from_float(float(inner_value))
        observed = bool(valid.iloc[index])
        payload: dict[str, Any] = {
            "inner_num": inner.numerator,
            "inner_den": inner.denominator,
            "threshold_num": threshold.numerator,
            "threshold_den": threshold.denominator,
            "observed": observed,
        }
        assert _invoke(checker, payload) == (0, b"ring-gate-accepted\n")
        assert _invoke(checker, {**payload, "observed": not observed}) == (
            1,
            b"rejected\n",
        )

    trace = (
        Path(__file__).resolve().parents[5]
        / "reports/science/analytical-love-ring-sensitivity/source-trace-cells.csv"
    )
    assert (
        hashlib.sha256(trace.read_bytes()).hexdigest()
        == "67ee3cc858b18b5b5c5383b7a99a683d397e8886b521bb4ae92458f0767747b6"
    )
    with trace.open(newline="", encoding="utf-8") as stream:
        rows = [row for row in csv.DictReader(stream) if row["scenario"] == "baseline"]
    assert len(rows) == 100
    for row in rows:
        index = int(row["ring"]) - 1
        assert float(row["inner"]) == float(rings["inner"].iloc[index])
        assert float(row["basin_diameter"]) == config.local_basin_diameter_m
        assert bool(row["mean"]) == bool(valid.iloc[index])
        assert (status.iloc[index][row["taxon"]] == "basin_mask") == (
            not bool(valid.iloc[index])
        )
    destination = result.write(tmp_path / "love")
    observed_status = pd.read_csv(
        destination / "aux_raw_mean_cell_status.csv", index_col=0
    )
    pd.testing.assert_frame_equal(observed_status, status, check_names=False)

    equal = {
        "inner_num": 15,
        "inner_den": 2,
        "threshold_num": 15,
        "threshold_den": 2,
        "observed": False,
    }
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="All-NaN slice encountered")
        boundary = local_workflow.run_love(
            local,
            regional,
            params["ppes"],
            rings,
            replace(config, local_basin_diameter_m=15.0),
        )
    boundary_valid = boundary.auxiliary["valid_ring"]
    assert isinstance(boundary_valid, pd.Series)
    assert float(rings["inner"].iloc[7]) == 15.0 / 2
    assert not bool(boundary_valid.iloc[7]) and bool(boundary_valid.iloc[8])
    assert _invoke(checker, equal) == (0, b"ring-gate-accepted\n")
    for bad in (
        {**equal, "observed": True},
        {**equal, "inner_den": 0},
        {**equal, "threshold_den": 0},
        {**equal, "observed": 0},
        {"observed": False},
    ):
        assert _invoke(checker, bad) == (1, b"rejected\n")


def test_no_local_pollen_refuses_before_love_gate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    local, regional, params, rings = load_love_example()
    local.iloc[:, 1:] = 0
    config = LoveConfig(
        "analytical", "lake", 300, 12.9, 10, repeats=2, stochastic=False
    )
    called = False

    def forbidden(*_args: Any, **_kwargs: Any) -> Any:
        nonlocal called
        called = True
        raise AssertionError("LOVE must not run for zero local pollen")

    monkeypatch.setattr(local_workflow, "LOVEr", forbidden)
    with pytest.raises(ValidationError, match="zero total pollen"):
        local_workflow.run_love(local, regional, params["ppes"], rings, config)
    assert not called
