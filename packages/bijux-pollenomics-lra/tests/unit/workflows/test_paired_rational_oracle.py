"""Independent rational controls for one synthetic paired reconstruction."""

from __future__ import annotations

from fractions import Fraction

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.models.configuration import (
    LoveConfig,
    LRAConfig,
    RevealsConfig,
)
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction import analytical, regional
from bijux_pollenomics_lra.workflows.paired import run_lra


def _reference() -> tuple[list[Fraction], list[list[Fraction]], list[list[Fraction]]]:
    counts = [Fraction(6), Fraction(9), Fraction(10)]
    ppe = [Fraction(2), Fraction(3), Fraction(5)]
    regional_k = [Fraction(1, 2), Fraction(1, 4), Fraction(1)]
    weights = [n / p / k for n, p, k in zip(counts, ppe, regional_k, strict=True)]
    regional_cover = [w / sum(weights) for w in weights]
    local_weights = [Fraction(n, p) for n, p in zip((2, 3, 5), (2, 3, 5), strict=True)]
    local = [w / sum(local_weights) for w in local_weights]
    raw = []
    for kreg, klocal in (([3, 1, 1], [1, 1, 1]), ([1, 1, 1], [1, 1, 1])):
        denominator = sum(v * k for v, k in zip(regional_cover, klocal, strict=True))
        correction = [
            v * k / denominator for v, k in zip(regional_cover, kreg, strict=True)
        ]
        raw.append(
            [
                local_fraction * (1 + sum(correction)) - c
                for local_fraction, c in zip(local, correction, strict=True)
            ]
        )
    adjusted = []
    for row in raw:
        positives = [max(value, Fraction(0)) for value in row]
        adjusted.append([value / sum(positives) for value in positives])
    return regional_cover, raw, adjusted


def _case(
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    speeds = [0.02, 0.03, 0.04]

    def regional_kernel(
        speed: float, kind: str, diameter: float, method: str, extent: float
    ) -> float:
        assert (kind, diameter, extent) == ("lake", 300, 100_000)
        return [0.5, 0.25, 1.0][speeds.index(speed)]

    def ring_kernel(
        speed: float, kind: str, diameter: float, method: str, extent: float
    ) -> float:
        index = speeds.index(speed)
        assert kind == "peatland"
        if extent == 100_000:
            return {10.0: [3, 1, 1], 20.0: [1, 1, 1]}[diameter][index]
        assert diameter == 10
        return {10.0: [1, 1, 1], 20.0: [1, 1, 1]}[extent][index]

    monkeypatch.setattr(regional, "DispersalFactorK", regional_kernel)
    monkeypatch.setattr(analytical, "DispersalFactorK", ring_kernel)
    columns = ["age", "A", "B", "C"]
    local = pd.DataFrame([[3000, 2, 3, 5]], columns=columns)
    source = pd.DataFrame([[3000, 6, 9, 10]], columns=columns)
    params = pd.DataFrame(
        {
            "Taxon": columns[1:],
            "fallspeed": speeds,
            "ppe": [2, 3, 5],
            "ppe.error": [0, 0, 0],
        }
    )
    rings = pd.DataFrame({"inner": [6, 10], "outer": [10, 20], "mean": [8, 15]})
    return local, source, params, rings


def _config(policy: str) -> LRAConfig:
    return LRAConfig(
        RevealsConfig("lake", 300, iterations=1, stochastic=False, retain_samples=True),
        LoveConfig(
            "analytical",
            "lake",
            300,
            10,
            2,
            repeats=1,
            stochastic=False,
            ppe_error=False,
            retain_samples=True,
            analytical_cover_policy=policy,
        ),
        seed=7,
    )


def test_paired_workflow_matches_independent_unrounded_rational_equations(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    local, source, params, rings = _case(monkeypatch)
    regional_cover, raw, adjusted = _reference()
    assert regional_cover == [Fraction(3, 10), Fraction(3, 5), Fraction(1, 10)]
    assert raw[0][0] < 0 and all(value > 0 for value in raw[1])
    # These are π multipliers for the declared annuli; fixture kernels are synthetic.
    assert (rings["outer"] ** 2 - rings["inner"] ** 2).tolist() == [64, 300]
    for policy in ("source-raw", "clip-and-renormalize"):
        result = run_lra(local, source, params, rings, _config(policy))
        assert result.regional.samples is not None
        np.testing.assert_allclose(
            result.regional.samples[0, 0] / 100,
            np.array(regional_cover, dtype=float),
            rtol=0,
            atol=1e-12,
        )
        np.testing.assert_allclose(
            result.local.samples["raw_cover"][0],
            np.array(raw, dtype=float),
            rtol=0,
            atol=1e-12,
        )
        expected = raw if policy == "source-raw" else adjusted
        np.testing.assert_allclose(
            result.local.samples["cover"][0],
            np.array(expected, dtype=float),
            rtol=0,
            atol=1e-12,
        )


def test_paired_oracle_discriminates_axis_ppe_and_premature_clipping(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    local, source, params, rings = _case(monkeypatch)
    _, raw, adjusted = _reference()
    with pytest.raises(ValidationError):
        run_lra(
            local[["age", "B", "A", "C"]], source, params, rings, _config("source-raw")
        )
    params["ppe"] = [2, 6, 5]
    changed = run_lra(local, source, params, rings, _config("source-raw"))
    assert changed.regional.samples is not None
    assert not np.allclose(
        changed.regional.samples[0, 0] / 100, [0.3, 0.6, 0.1], rtol=0, atol=1e-12
    )
    premature = [
        max(Fraction(1, 3) - v, Fraction(0))
        for v in (Fraction(9, 10), Fraction(3, 5), Fraction(1, 10))
    ]
    premature = [v / sum(premature) for v in premature]
    assert premature != adjusted[0] and raw[0][0] < 0


def test_kilometre_value_cannot_replace_metre_cutoff() -> None:
    with pytest.raises(ValidationError, match="radius cannot exceed"):
        RevealsConfig("lake", 300, iterations=1, stochastic=False, region_cutoff_m=100)
