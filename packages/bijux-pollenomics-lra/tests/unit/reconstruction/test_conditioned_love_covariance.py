"""Conditional LOVE covariance uses whole valid draws and explicit support."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.models.configuration import LoveConfig
from bijux_pollenomics_lra.reconstruction import analytical
from bijux_pollenomics_lra.resources.examples import load_love_example
from bijux_pollenomics_lra.workflows.local import run_love


def test_conditional_covariance_uses_only_valid_whole_draws_and_roundtrips(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    local, regional, params, rings = load_love_example()
    original = analytical._lov_arrays
    calls = 0
    witness = [[0.70, 0.35, -0.05], [-0.02, 0.51, 0.51], [-0.03, -0.02, 0.0]]

    def injected(*args: object, **kwargs: object) -> np.ndarray:
        nonlocal calls
        values = original(*args, **kwargs)  # type: ignore[arg-type]
        if calls % 3 == 0:
            values[:] = 0
            values[:3] = witness[calls // 3]
        calls += 1
        return values

    monkeypatch.setattr(analytical, "_lov_arrays", injected)
    config = LoveConfig(
        "analytical",
        "lake",
        300,
        12.9,
        10,
        repeats=3,
        stochastic=False,
        retain_samples=True,
    )
    result = run_love(local, regional, params["ppes"], rings, config)
    rows = result.auxiliary["cover_draw_covariance"]
    accounting = result.auxiliary["cover_draw_accounting"]
    assert accounting.iloc[7]["valid"] == 2
    assert accounting.iloc[7]["zero_positive_mass"] == 1
    ring = rows[rows["ring"] == "ring_8"]
    taxa = list(result.cover["mean"].columns)
    pivot = ring.pivot(index="taxon_i", columns="taxon_j", values="covariance").loc[
        taxa, taxa
    ]
    expected = np.zeros((len(taxa), len(taxa)))
    expected[:3, :3] = [
        [2 / 9, -1 / 18, -1 / 6],
        [-1 / 18, 1 / 72, 1 / 24],
        [-1 / 6, 1 / 24, 1 / 8],
    ]
    np.testing.assert_allclose(pivot.to_numpy(), expected, atol=1e-15)
    np.testing.assert_allclose(pivot.to_numpy().sum(axis=0), 0, atol=1e-15)
    assert rows[rows["ring"] == "ring_1"]["covariance"].isna().all()
    assert set(rows[rows["ring"] == "ring_1"]["covariance_status"]) == {"unsupported"}
    assert result.samples["raw_cover"][0, 7, 2] == -0.05
    path = result.write(tmp_path / "result")
    saved = pd.read_csv(path / "aux_cover_draw_covariance.csv", index_col=0)
    pd.testing.assert_frame_equal(
        saved, rows, check_dtype=False, check_names=False, atol=1e-15
    )
    contract = json.loads((path / "result_contract.json").read_text())
    assert contract["cover_draw_covariance_artifact"] == "aux_cover_draw_covariance.csv"
    assert contract["cover_draw_covariance_ddof"] == 1


def test_single_valid_draw_has_no_sample_covariance(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    local, regional, params, rings = load_love_example()
    original = analytical._lov_arrays
    calls = 0

    def injected(*args: object, **kwargs: object) -> np.ndarray:
        nonlocal calls
        values = original(*args, **kwargs)  # type: ignore[arg-type]
        if calls % 3 == 0 and calls // 3 > 0:
            values[:] = -1.0
        calls += 1
        return values

    monkeypatch.setattr(analytical, "_lov_arrays", injected)
    config = LoveConfig(
        "analytical",
        "lake",
        300,
        12.9,
        10,
        repeats=3,
        stochastic=False,
        retain_samples=True,
    )
    result = run_love(local, regional, params["ppes"], rings, config)
    assert result.auxiliary["cover_draw_accounting"].iloc[7]["valid"] == 1
    covariance = result.auxiliary["cover_draw_covariance"]
    assert covariance[covariance["ring"] == "ring_8"]["covariance"].isna().all()
    assert set(covariance[covariance["ring"] == "ring_8"]["covariance_status"]) == {
        "insufficient_draws"
    }


def test_no_valid_draw_refuses_instead_of_reporting_covariance(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_lra.reconstruction.composition import LoveCoverDrawError

    local, regional, params, rings = load_love_example()
    monkeypatch.setattr(
        analytical,
        "_lov_arrays",
        lambda *args, **kwargs: np.full(len(local.columns) - 1, -1.0),
    )
    config = LoveConfig(
        "analytical",
        "lake",
        300,
        12.9,
        10,
        repeats=2,
        stochastic=False,
        retain_samples=True,
    )
    with pytest.raises(LoveCoverDrawError, match="no valid cover draws"):
        run_love(local, regional, params["ppes"], rings, config)


def test_covariance_is_opted_in_with_retained_conditioned_draws() -> None:
    local, regional, params, rings = load_love_example()
    for policy, retain in [("source-raw", True), ("clip-and-renormalize", False)]:
        config = LoveConfig(
            "analytical",
            "lake",
            300,
            12.9,
            10,
            repeats=2,
            stochastic=False,
            retain_samples=retain,
            analytical_cover_policy=policy,
        )
        result = run_love(local, regional, params["ppes"], rings, config)
        assert "cover_draw_covariance" not in result.auxiliary


def test_covariance_rejects_nonfinite_valid_vectors_and_supports_one_taxon() -> None:
    from bijux_pollenomics_lra.models.errors import ValidationError
    from bijux_pollenomics_lra.reconstruction.composition import (
        conditioned_draw_covariance,
    )

    values = np.array([[[1.0]], [[1.0]]])
    status = np.array([["valid"], ["valid"]])
    result = conditioned_draw_covariance(values, status, ["A"])
    assert result.iloc[0]["covariance"] == 0
    values[0, 0, 0] = np.nan
    with pytest.raises(ValidationError, match="finite"):
        conditioned_draw_covariance(values, status, ["A"])


def test_underflowing_positive_variance_is_unknown_but_exact_cancellation_is_zero() -> (
    None
):
    from bijux_pollenomics_lra.reconstruction.composition import (
        conditioned_draw_covariance,
    )

    status = np.array([["valid"], ["valid"]])
    tiny = np.array([[[1.0, 1e-200]], [[1.0, 2e-200]]])
    result = conditioned_draw_covariance(tiny, status, ["A", "B"])
    variance = result[(result["taxon_i"] == "B") & (result["taxon_j"] == "B")].iloc[0]
    assert np.isnan(variance["covariance"])
    assert variance["covariance_status"] == "numerically_unresolved"

    cancelling = np.array([[[0.0, 0.5, 0.5]], [[0.25, 0.0, 0.75]], [[0.5, 0.5, 0.0]]])
    result = conditioned_draw_covariance(
        cancelling, np.array([["valid"], ["valid"], ["valid"]]), ["A", "B", "C"]
    )
    covariance = result[(result["taxon_i"] == "A") & (result["taxon_j"] == "B")].iloc[0]
    assert covariance["covariance"] == 0
    assert covariance["covariance_status"] == "estimated"


def test_underflow_is_preserved_as_unknown_in_result_bundle(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    local, regional, params, rings = load_love_example()
    original = analytical._lov_arrays
    calls = 0

    def injected(*args: object, **kwargs: object) -> np.ndarray:
        nonlocal calls
        values = original(*args, **kwargs)  # type: ignore[arg-type]
        if calls % 3 == 0:
            values[:] = 0
            values[0] = 1.0
            values[1] = (1 if calls == 0 else 2) * 1e-200
        calls += 1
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
    )
    result = run_love(local, regional, params["ppes"], rings, config)
    taxon = result.cover["mean"].columns[1]
    bundle = result.write(tmp_path / "result")
    table = pd.read_csv(bundle / "aux_cover_draw_covariance.csv", index_col=0)
    row = table[
        (table["ring"] == "ring_8")
        & (table["taxon_i"] == taxon)
        & (table["taxon_j"] == taxon)
    ].iloc[0]
    assert np.isnan(row["covariance"])
    assert row["covariance_status"] == "numerically_unresolved"
    assert row["valid_draws"] == 2


def test_exhausted_exact_zero_budget_is_unknown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_lra.reconstruction import composition

    monkeypatch.setattr(composition, "COVARIANCE_EXACT_ZERO_WORK_BUDGET", 0)
    draws = np.array([[[0.0, 0.5, 0.5]], [[0.25, 0.0, 0.75]], [[0.5, 0.5, 0.0]]])
    status = np.array([["valid"], ["valid"], ["valid"]])
    result = composition.conditioned_draw_covariance(draws, status, ["A", "B", "C"])
    row = result[(result["taxon_i"] == "A") & (result["taxon_j"] == "B")].iloc[0]
    assert np.isnan(row["covariance"])
    assert row["covariance_status"] == "numerically_unresolved"
    diagonal = result[(result["taxon_i"] == "A") & (result["taxon_j"] == "A")].iloc[0]
    assert diagonal["covariance_status"] == "estimated"


def test_covariance_output_limit_is_checked_before_quadratic_allocation() -> None:
    from bijux_pollenomics_lra.models.errors import ValidationError
    from bijux_pollenomics_lra.reconstruction.composition import (
        conditioned_draw_covariance,
    )

    draws = np.ones((2, 1, 317))
    with pytest.raises(ValidationError, match="output limit") as error:
        conditioned_draw_covariance(
            draws, np.array([["valid"], ["valid"]]), [str(i) for i in range(317)]
        )
    assert error.value.reason_code == "love_covariance_resource_limit"


def test_constant_draws_have_exact_zero_covariance() -> None:
    from bijux_pollenomics_lra.reconstruction.composition import (
        conditioned_draw_covariance,
    )

    draws = np.array([[[0.1, 0.9]], [[0.1, 0.9]], [[0.1, 0.9]]])
    result = conditioned_draw_covariance(
        draws, np.array([["valid"], ["valid"], ["valid"]]), ["A", "B"]
    )
    assert (result["covariance"] == 0).all()
    assert (result["covariance_status"] == "estimated").all()


def test_resource_limited_covariance_keeps_existing_love_result(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from bijux_pollenomics_lra.workflows import local as local_workflow

    monkeypatch.setattr(local_workflow, "MAX_COVARIANCE_ENTRIES", 1)
    local, regional, params, rings = load_love_example()
    config = LoveConfig(
        "analytical",
        "lake",
        300,
        12.9,
        10,
        repeats=2,
        stochastic=False,
        retain_samples=True,
    )
    result = run_love(local, regional, params["ppes"], rings, config)
    assert "cover_draw_covariance" not in result.auxiliary
    assert (
        result.auxiliary["cover_draw_covariance_disposition"]["status"]
        == "not_computed_resource_limit"
    )
    assert "raw_cover" in result.samples
    path = result.write(tmp_path / "result")
    contract = json.loads((path / "result_contract.json").read_text())
    assert contract["cover_draw_covariance_status"] == "not_computed_resource_limit"
