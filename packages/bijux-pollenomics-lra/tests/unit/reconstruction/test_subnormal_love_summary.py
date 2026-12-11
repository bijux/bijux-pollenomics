"""LOVE summaries preserve representable spread when variance is subnormal."""

from decimal import Decimal, localcontext
from pathlib import Path
from typing import Any, cast

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.api import LoveConfig, run_love
from bijux_pollenomics_lra.reconstruction import analytical
from bijux_pollenomics_lra.reconstruction.inputs import _summary_frames
from bijux_pollenomics_lra.resources.examples import load_love_example


def _reference(value: float) -> float:
    with localcontext() as context:
        context.prec = 100
        return float(Decimal.from_float(value) / Decimal(2).sqrt())


@pytest.mark.parametrize("value", [1e-160, 1e-161, 1e-162])
def test_small_representable_sd_matches_high_precision_reference(value: float) -> None:
    draws = np.array([[[0.0]], [[value]]])
    result = _summary_frames(draws, np.array([1.0]), ["taxon"], include_sd=True)
    assert result["SD"].iloc[0, 0] == pytest.approx(_reference(value), rel=5e-15, abs=0)


def test_normal_constant_and_singleton_populations_keep_prior_semantics() -> None:
    values = np.array([[[0.0, 2.0, np.nan]], [[1.0, 2.0, 1.0]]])
    result = _summary_frames(
        values, np.array([1.0]), ["normal", "constant", "singleton"], include_sd=True
    )["SD"]
    assert result.iloc[0, 0] == np.std([0.0, 1.0], ddof=1)
    assert result.iloc[0, 1] == 0.0
    assert np.isnan(cast(float, result.iloc[0, 2]))


@pytest.mark.parametrize("mean_na_rm", [True, False])
def test_small_spread_with_missing_and_infinite_draws_keeps_summary_semantics(
    mean_na_rm: bool,
) -> None:
    values = np.array([[[0.0, 0.0]], [[1e-161, 1e-161]], [[np.nan, np.inf]]])
    result = _summary_frames(
        values,
        np.array([1.0]),
        ["missing", "infinite"],
        include_sd=True,
        mean_na_rm=mean_na_rm,
    )
    assert result["SD"].iloc[0, 0] == pytest.approx(
        _reference(1e-161), rel=5e-15, abs=0
    )
    assert np.isnan(cast(float, result["SD"].iloc[0, 1]))
    assert (
        np.isnan(cast(float, result["mean"].iloc[0, 0]))
        if not mean_na_rm
        else result["mean"].iloc[0, 0] == 5e-162
    )
    assert np.isinf(cast(float, result["mean"].iloc[0, 1]))
    with np.errstate(invalid="ignore"):
        for name, quantile in (("Q10", 0.1), ("Q90", 0.9)):
            expected = np.nanquantile(values, quantile, axis=0, method="linear")
            np.testing.assert_equal(result[name].to_numpy(), expected)


def test_actual_conditioned_love_and_written_sd_preserve_subnormal_variance(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    original = analytical._lov_arrays
    calls = 0

    def synthetic(*args: Any, **kwargs: Any) -> np.ndarray:
        nonlocal calls
        values = original(*args, **kwargs)
        values[:] = 0
        values[0] = 0 if calls // 3 == 0 else 1e-161
        values[1] = 1.0
        calls += 1
        return values

    monkeypatch.setattr(analytical, "_lov_arrays", synthetic)
    local, regional, params, rings = load_love_example()
    result = run_love(
        local,
        regional,
        params["ppes"],
        rings,
        LoveConfig(
            "analytical",
            "lake",
            300,
            12.9,
            10,
            repeats=2,
            stochastic=False,
            retain_samples=True,
        ),
    )
    expected = _reference(1e-161)
    assert result.cover["sd"].iloc[7, 0] == pytest.approx(expected, rel=5e-15, abs=0)
    assert result.auxiliary["cover_draw_status"].iloc[:, 7].tolist() == [
        "valid",
        "valid",
    ]
    output = result.write(tmp_path / "love")
    saved = pd.read_csv(output / "cover_sd.csv", index_col=0)
    assert saved.iloc[7, 0] == pytest.approx(expected, rel=5e-15, abs=0)
