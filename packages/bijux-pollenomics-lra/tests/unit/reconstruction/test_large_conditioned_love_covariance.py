"""Exact stored-draw covariance for realistically sized synthetic panels."""

from fractions import Fraction
from pathlib import Path
from typing import cast

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.reconstruction import composition
from bijux_pollenomics_lra.reconstruction.covariance import (
    integer_binary64_sample_covariance,
)


def _reference(values: np.ndarray, i: int, j: int) -> float:
    """Independent centered rational calculation over the represented values."""
    left = [Fraction.from_float(float(value)) for value in values[:, i]]
    right = [Fraction.from_float(float(value)) for value in values[:, j]]
    n = len(left)
    left_mean, right_mean = sum(left) / n, sum(right) / n
    return float(
        sum(
            (a - left_mean) * (b - right_mean) for a, b in zip(left, right, strict=True)
        )
        / (n - 1)
    )


def test_large_panel_exact_covariance_and_symmetry() -> None:
    rng = np.random.default_rng(42)
    draws = rng.dirichlet(np.ones(31), size=(1000, 10))
    status = np.full((1000, 10), "valid")
    taxa = [f"taxon_{i}" for i in range(31)]
    result = composition.conditioned_draw_covariance(draws, status, taxa)
    assert len(result) == 10 * 31 * 31
    assert (result.covariance_status == "estimated").all()
    for ring, i, j in [(0, 0, 0), (0, 0, 1), (4, 7, 9), (9, 30, 30)]:
        matrix = (
            result[result.ring == f"ring_{ring + 1}"]
            .covariance.to_numpy()
            .reshape(31, 31)
        )
        assert matrix[i, j] == _reference(draws[:, ring, :], i, j)
        np.testing.assert_array_equal(matrix, matrix.T)
        assert np.diag(matrix).min() >= 0


def test_exact_near_cancellation_and_underflow() -> None:
    low = np.nextafter(0.5, 0.0)
    high = np.nextafter(0.5, 1.0)
    values = np.array([[0.5, 0.5], [low, high], [high, low], [0.5, 0.5]])
    matrix = integer_binary64_sample_covariance(values, max_operand_bits=256)
    assert matrix is not None
    for i in range(2):
        for j in range(2):
            assert matrix[i, j] == _reference(values, i, j)
    tiny = np.array([[0.0], [1e-200]])
    small = integer_binary64_sample_covariance(tiny, max_operand_bits=256)
    assert small is not None and np.isnan(small[0, 0])


def test_integer_operand_and_work_budgets_preserve_unresolved(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(composition, "COVARIANCE_EXACT_WORK_BUDGET", 0)
    monkeypatch.setattr(composition, "COVARIANCE_EXACT_ZERO_WORK_BUDGET", 0)
    draws = np.zeros((100, 1, 2))
    draws[1::2, 0, 0] = 1.0
    draws[::2, 0, 1] = 1e-200
    draws[1::2, 0, 1] = 1.0
    status = np.full((100, 1), "valid")
    output = composition.conditioned_draw_covariance(draws, status, ["a", "b"])
    assert (output.covariance_status == "numerically_unresolved").all()
    monkeypatch.setattr(composition, "COVARIANCE_INTEGER_WORK_BUDGET", 0)
    ordinary = np.tile(np.array([[[0.2, 0.8]], [[0.8, 0.2]]]), (50, 1, 1))
    output = composition.conditioned_draw_covariance(ordinary, status, ["a", "b"])
    assert (output.covariance_status == "numerically_unresolved").all()


@pytest.mark.parametrize("ring_profile", ["legacy-radius-v1", "ordered-ring-id-v1"])
def test_actual_love_reports_large_conditioned_covariance(
    tmp_path: Path, ring_profile: str
) -> None:
    from bijux_pollenomics_lra.api import LoveConfig, run_love
    from bijux_pollenomics_lra.resources.examples import load_love_example

    _, _, _, rings = load_love_example()
    taxa = [f"taxon_{i}" for i in range(31)]
    local = pd.DataFrame([[1, *range(10, 41)]], columns=["coordinate", *taxa])
    regional = pd.DataFrame([[1, *range(5, 36)]], columns=["coordinate", *taxa])
    params = pd.DataFrame(
        {
            "Taxon": taxa,
            "fallspeed": np.linspace(0.02, 0.06, 31),
            "ppe": np.linspace(1, 3, 31),
            "ppe.error": np.linspace(0.1, 0.3, 31),
        }
    )
    result = run_love(
        local,
        regional,
        params,
        rings,
        LoveConfig(
            "analytical",
            "lake",
            300,
            12.9,
            17,
            repeats=1000,
            stochastic=True,
            seed=42,
            retain_samples=True,
            ring_identity_profile=ring_profile,
        ),
    )
    matrix = cast(pd.DataFrame, result.auxiliary["cover_draw_covariance"])
    assert (matrix.covariance_status == "estimated").sum() == 10 * 31 * 31
    ring = matrix[matrix.ring == "ring_8"].covariance.to_numpy().reshape(31, 31)
    assert ring[0, 1] == _reference(result.samples["cover"][:, 7, :], 0, 1)
    if ring_profile == "ordered-ring-id-v1":
        assert result.cover["mean"].index[7] == "ring_8"
        assert result.auxiliary["ring_geometry"].index[7] == "ring_8"
    saved = result.write(tmp_path / "love")
    persisted = pd.read_csv(saved / "aux_cover_draw_covariance.csv", index_col=0)
    assert (persisted.covariance_status == "estimated").sum() == 10 * 31 * 31
