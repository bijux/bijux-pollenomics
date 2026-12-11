"""Qualify the opt-in REVEALS precision at the real paired LOVE handoff."""

from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.models.configuration import (
    LoveConfig,
    LRAConfig,
    RevealsConfig,
)
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.workflows import paired
from bijux_pollenomics_lra.workflows.local import run_love as original
from bijux_pollenomics_lra.workflows.regional import run_reveals
from bijux_pollenomics_lra.workflows.series import run_lra_series


def _inputs() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    pollen = pd.DataFrame({"coordinate": [0], "A": [1], "B": [1]})
    params = pd.DataFrame(
        {
            "Taxon": ["A", "B"],
            "ppe": [1e7, 1.0],
            "ppe.error": [0.0, 0.0],
            "fallspeed": [0.02, 0.02],
        }
    )
    rings = pd.DataFrame({"inner": [10.0], "outer": [100.0], "mean": [55.0]})
    return pollen, params, rings


def _config(precision: str, retain: bool) -> LRAConfig:
    return LRAConfig(
        RevealsConfig(
            "lake",
            300,
            iterations=1,
            stochastic=False,
            retain_samples=retain,
            draw_precision=precision,
        ),
        LoveConfig("analytical", "lake", 300, 10, 1, repeats=1, stochastic=False),
    )


@pytest.mark.parametrize("retain", [False, True])
def test_unrounded_regional_draw_reaches_love_and_records_policy(
    retain: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    pollen, params, rings = _inputs()
    handoffs: list[np.ndarray] = []

    def capture(*args: Any, **kwargs: Any) -> Any:
        handoffs.append(np.array(kwargs["regional_cover_draws"], copy=True))
        return original(*args, **kwargs)

    monkeypatch.setattr(paired, "run_love", capture)
    source = paired.run_lra(
        pollen, pollen, params, rings, _config("disqover-rounded-v1", retain)
    )
    raw = paired.run_lra(pollen, pollen, params, rings, _config("unrounded-v1", retain))
    assert handoffs[0][0, 0] == 0
    assert handoffs[1][0, 0] == pytest.approx(1 / (1e7 + 1), rel=1e-12)
    assert (
        raw.local.cover["mean"].to_numpy(dtype=float)[0, 0]
        != source.local.cover["mean"].to_numpy(dtype=float)[0, 0]
    )
    assert raw.regional.manifest.parameters["draw_precision"] == "unrounded-v1"
    assert raw.regional.manifest.compatibility_mode == "reveals-unrounded-v1"
    assert raw.manifest.compatibility_mode.endswith("+reveals-unrounded-v1")
    assert "draw_precision" not in source.regional.manifest.parameters
    assert (raw.regional.samples is not None) is retain
    if retain:
        assert raw.regional.samples is not None
        np.testing.assert_array_equal(raw.regional.samples[0, 0] / 100, handoffs[1][0])


def test_retained_unrounded_handoff_writes_with_existing_integrity_check(
    tmp_path: Path,
) -> None:
    pollen, params, rings = _inputs()
    result = paired.run_lra(
        pollen, pollen, params, rings, _config("unrounded-v1", True)
    )
    target = result.write(tmp_path / "paired")
    with np.load(target / "regional_reveals/monte_carlo_samples.npz") as archive:
        assert archive["cover"][0, 0, 0] > 0


def test_standalone_reveals_exposes_raw_draws_and_matching_summary() -> None:
    pollen, params, _ = _inputs()
    result = run_reveals(pollen, params, _config("unrounded-v1", True).reveals)
    assert result.samples is not None
    assert result.samples[0, 0, 0] > 0
    assert result.table["A.mean"].to_numpy(dtype=float)[0] == result.samples[0, 0, 0]
    assert result.manifest.compatibility_mode == "reveals-unrounded-v1"


def test_unrounded_series_manifest_names_precision() -> None:
    pollen, params, rings = _inputs()
    result = run_lra_series(
        pollen,
        pollen,
        params,
        rings,
        replace(_config("unrounded-v1", False), seed=7),
        series_seed_profile="coordinate-rational-sha256-v1",
    )
    assert result.manifest.compatibility_mode.endswith("+reveals-unrounded-v1")
    assert (
        result.manifest.parameters["series_seed_profile"]
        == "coordinate-rational-sha256-v1"
    )
    assert all(
        run.manifest.compatibility_mode.endswith("+reveals-unrounded-v1")
        for run in result.runs.values()
    )


def test_unrounded_draws_reach_optimized_love() -> None:
    pollen, params, _ = _inputs()
    inner = np.array([10.0, 100.0])
    outer = np.array([100.0, 1000.0])
    area = np.pi * (outer**2 - inner**2)
    rings = pd.DataFrame(
        {
            "inner": inner,
            "outer": outer,
            "mean": (inner + outer) / 2,
            "ring": area,
            "terrestrial": area,
        }
    )
    config = LRAConfig(
        RevealsConfig(
            "lake",
            300,
            iterations=1,
            stochastic=False,
            retain_samples=True,
            draw_precision="unrounded-v1",
        ),
        LoveConfig(
            "optimized",
            "lake",
            300,
            10,
            1,
            repeats=1,
            stochastic=False,
            optimized_profile="ring-taxon-preserving",
        ),
    )
    result = paired.run_lra(
        pollen, pollen, params, rings, config, replay_candidates=np.array([[0.5, 0.5]])
    )
    assert result.regional.samples is not None
    assert result.regional.samples[0, 0, 0] > 0
    assert result.local.manifest.parameters["paired_regional_cover_draws"] is True
    assert (
        result.manifest.compatibility_mode
        == "ring-taxon-preserving+reveals-unrounded-v1"
    )


def test_unknown_draw_precision_is_refused() -> None:
    with pytest.raises(ValidationError, match="draw_precision"):
        RevealsConfig("lake", 300, draw_precision="unknown")


def test_unrounded_handoff_refuses_fraction_conversion_underflow() -> None:
    pollen, params, rings = _inputs()
    pollen["A"] = [np.nextafter(0.0, 1.0)]
    params.loc[0, "ppe"] = 10.0
    with pytest.raises(ValidationError, match="loses positive support"):
        paired.run_lra(pollen, pollen, params, rings, _config("unrounded-v1", True))
