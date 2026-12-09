"""Nonfinite analytical draws must not appear as zero outliers."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.dispersal.kernels import DispersalFactorK
from bijux_pollenomics_lra.models.configuration import LoveConfig
from bijux_pollenomics_lra.reconstruction import analytical
from bijux_pollenomics_lra.reconstruction.composition import LoveCoverDrawError
from bijux_pollenomics_lra.resources.examples import load_love_example
from bijux_pollenomics_lra.workflows.local import run_love


@pytest.mark.parametrize("policy", ["source-raw", "clip-and-renormalize"])
@pytest.mark.parametrize("invalid", [np.nan, np.inf, -np.inf])
def test_nonfinite_draw_is_not_a_zero_outlier(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, policy: str, invalid: float
) -> None:
    local, regional, params, rings = load_love_example()
    original = analytical._lov_arrays
    calls = 0

    def injected(*args: object, **kwargs: object) -> np.ndarray:
        nonlocal calls
        values = original(*args, **kwargs)  # type: ignore[arg-type]
        calls += 1
        if calls == 1:
            values[0] = invalid
        if calls == 2:
            values[0] = -0.25
        return values

    monkeypatch.setattr(analytical, "_lov_arrays", injected)
    config = LoveConfig(
        "analytical",
        "lake",
        300,
        12.9,
        10,
        repeats=2,
        stochastic=False,
        retain_samples=True,
        analytical_cover_policy=policy,
    )
    if policy == "clip-and-renormalize":
        with pytest.raises(LoveCoverDrawError, match="nonfinite"):
            run_love(local, regional, params["ppes"], rings, config)
        return
    result = run_love(local, regional, params["ppes"], rings, config)
    assert result.outlier is not None
    assert result.outlier.iloc[:7].isna().all()
    assert np.isnan(result.outlier.iloc[7])
    assert result.outlier_quantile is not None
    assert np.isnan(result.outlier_quantile.iloc[7])
    assert result.outlier.iloc[8] >= 1
    accounting = result.auxiliary["raw_outlier_draw_accounting"]
    assert accounting.iloc[7]["attempted"] == 2
    assert accounting.iloc[7]["nonfinite"] == 1
    assert accounting.iloc[7]["finite"] == 1
    assert accounting.iloc[0]["attempted"] == 0
    raw = result.samples["raw_cover"]
    assert not np.isfinite(raw[0, 7, 0])
    assert raw[0, 8, 0] == -0.25

    destination = result.write(tmp_path / "result")
    saved = pd.read_csv(destination / "outliers.csv", index_col=0).to_numpy(dtype=float)
    assert np.isnan(saved[7, 0])
    assert saved[8, 0] >= 1
    saved_quantiles = pd.read_csv(
        destination / "outliers_quantiles.csv", index_col=0
    ).to_numpy(dtype=float)
    assert np.isnan(saved_quantiles[7, 0])
    saved_accounting = pd.read_csv(
        destination / "aux_raw_outlier_draw_accounting.csv", index_col=0
    )
    assert saved_accounting.iloc[7]["nonfinite"] == 1
    contract = json.loads((destination / "result_contract.json").read_text())
    assert contract["outlier_basis"] == "raw-analytical-cover"
    assert (
        contract["raw_outlier_draw_accounting_artifact"]
        == "aux_raw_outlier_draw_accounting.csv"
    )
    checksum = json.loads((destination / "checksums.json").read_text())
    accounting_path = destination / "aux_raw_outlier_draw_accounting.csv"
    assert (
        checksum[accounting_path.name]["sha256"]
        == hashlib.sha256(accounting_path.read_bytes()).hexdigest()
    )
    with np.load(destination / "monte_carlo_samples.npz") as samples:
        assert not np.isfinite(samples["raw_cover"][0, 7, 0])
        assert samples["raw_cover"][0, 8, 0] == -0.25


def test_nonfinite_regional_factor_is_not_reported_as_zero_outliers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    local, regional, params, rings = load_love_example()
    original = DispersalFactorK
    calls = 0

    def injected(*args: object, **kwargs: object) -> float:
        nonlocal calls
        calls += 1
        return float("nan") if calls == 1 else float(original(*args, **kwargs))  # type: ignore[arg-type]

    monkeypatch.setattr(analytical, "DispersalFactorK", injected)
    config = LoveConfig(
        "analytical",
        "lake",
        300,
        12.9,
        10,
        repeats=1,
        stochastic=False,
        analytical_cover_policy="source-raw",
    )
    result = run_love(local, regional, params["ppes"], rings, config)
    assert result.outlier is not None
    assert result.outlier.iloc[:7].isna().all()
    assert np.isnan(result.outlier.iloc[7])
    assert np.isfinite(result.outlier.iloc[8:]).all()
    accounting = result.auxiliary["raw_outlier_draw_accounting"]
    assert accounting.iloc[7]["nonfinite"] == 1
    assert accounting.iloc[8]["finite"] == 1
