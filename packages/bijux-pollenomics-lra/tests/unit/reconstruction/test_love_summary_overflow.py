"""Analytical LOVE summaries retain finite values under aggregate overflow."""

from fractions import Fraction
from itertools import permutations
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.models.configuration import LoveConfig
from bijux_pollenomics_lra.models.results import LoveResult
from bijux_pollenomics_lra.reconstruction.inputs import _summary_frames
from bijux_pollenomics_lra.resources.examples import load_love_example
from bijux_pollenomics_lra.workflows.local import run_love


def _summary(
    values: list[float], *, remove_nan: bool = True
) -> dict[str, pd.DataFrame]:
    return _summary_frames(
        np.array(values)[:, None, None],
        np.array([1.0]),
        ["taxon"],
        include_sd=True,
        mean_na_rm=remove_nan,
    )


def test_finite_opposite_extremes_keep_ordered_linear_quantiles_and_sd() -> None:
    s = _summary([-1e308, 1e308])
    assert s["Q10"].iat[0, 0] == pytest.approx(-8e307, rel=2e-15)
    assert s["Q90"].iat[0, 0] == pytest.approx(8e307, rel=2e-15)
    assert s["SD"].iat[0, 0] == pytest.approx(np.sqrt(2) * 1e308, rel=2e-15)


def test_overflowed_sum_recovers_exact_cancellation_and_tiny_residual() -> None:
    s = _summary([1e308, 1e308, -1e308, -1e308, 1e-300])
    assert s["mean"].iat[0, 0] == pytest.approx(2e-301, rel=1e-15, abs=0)


def test_finite_signed_means_keep_small_residual_in_every_order() -> None:
    for values in permutations([1e16, 1.0, -1e16]):
        assert _summary(list(values))["mean"].iat[0, 0] == float(Fraction(1, 3))
        assert _summary([*values, np.nan])["mean"].iat[0, 0] == float(Fraction(1, 3))
        assert _summary([*values, np.nan], remove_nan=False)["mean"].isna().iat[0, 0]
    assert _summary([1e16, -1e16, np.inf])["mean"].iat[0, 0] == np.inf
    smallest = np.nextafter(0.0, 1.0)
    assert _summary([smallest, -smallest, smallest])["mean"].isna().iat[0, 0]


def test_signed_mean_budget_refuses_all_affected_cells_independent_of_order(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_lra.reconstruction import inputs

    values = np.array([[1e16, 3.0, 2.0], [1.0, -1.0, 4.0], [-1e16, 2.0, 6.0]])[
        :, None, :
    ]
    monkeypatch.setattr(inputs, "SUMMARY_SIGNED_MEAN_WORK_BUDGET", 5)
    for draws in (values, values[:, :, ::-1]):
        result = _summary_frames(draws, np.array([1.0]), ["a", "b", "c"])
        assert np.isnan(result["mean"].to_numpy()).sum() == 2
        assert 4.0 in result["mean"].to_numpy()
    monkeypatch.setattr(inputs, "SUMMARY_SIGNED_MEAN_WORK_BUDGET", 6)
    result = _summary_frames(values, np.array([1.0]), ["a", "b", "c"])
    np.testing.assert_array_equal(
        result["mean"].to_numpy(), [[float(Fraction(1, 3)), float(Fraction(4, 3)), 4.0]]
    )


def test_missing_and_infinite_inputs_keep_existing_semantics() -> None:
    assert _summary([1e308, 1e308, np.nan])["mean"].iat[0, 0] == 1e308
    assert _summary([1e308, 1e308, np.nan], remove_nan=False)["mean"].isna().iat[0, 0]
    assert _summary([1e308, np.inf])["mean"].iat[0, 0] == np.inf
    assert _summary([1e308])["SD"].isna().iat[0, 0]


def test_unrepresentable_sd_is_not_presented_as_finite() -> None:
    s = _summary([-np.finfo(float).max, np.finfo(float).max])
    assert s["SD"].isna().iat[0, 0]


def _public_love(regional_draws: np.ndarray) -> LoveResult:
    local, regional, params, _ = load_love_example()
    local, regional = local.iloc[:, :3].copy(), regional.iloc[:, :3].copy()
    ppe = params["ppes"].iloc[:2].copy()
    ppe["fallspeed"] = [0.04, 0.01]
    inner = float(np.nextafter(50.0, np.inf))
    outer = float(np.nextafter(np.nextafter(inner, np.inf), np.inf))
    rings = pd.DataFrame({"inner": [inner], "outer": [outer], "mean": [inner]})
    config = LoveConfig(
        "analytical",
        "lake",
        100,
        100.0,
        1,
        distance_weighting="lsm unstable",
        repeats=len(regional_draws),
        stochastic=False,
        retain_samples=True,
        analytical_cover_policy="source-raw",
    )
    with np.errstate(all="ignore"):
        return run_love(
            local, regional, ppe, rings, config, regional_cover_draws=regional_draws
        )


def test_public_love_finite_sd_survives_result_and_csv(tmp_path: Path) -> None:
    result = _public_love(np.array([[0.5, 0.5], [1.0, 1e-291]]))
    vals = result.samples["cover"][:, 0, 1]
    assert np.isfinite(vals).all()
    expected = abs(vals[1] - vals[0]) / np.sqrt(2)
    assert result.cover["sd"].iat[0, 1] == pytest.approx(expected, rel=1e-14)
    saved = pd.read_csv(result.write(tmp_path / "sd") / "cover_sd.csv", index_col=0)
    assert saved.iat[0, 1] == pytest.approx(expected, rel=1e-14)


def test_public_love_constant_finite_mean_survives_result_and_csv(
    tmp_path: Path,
) -> None:
    result = _public_love(np.tile([1.0, 1e-291], (100, 1)))
    vals = result.samples["cover"][:, 0, 1]
    assert np.isfinite(vals).all() and np.all(vals == vals[0])
    assert result.cover["mean"].iat[0, 1] == vals[0]
    saved = pd.read_csv(result.write(tmp_path / "mean") / "cover_mean.csv", index_col=0)
    assert saved.iat[0, 1] == pytest.approx(vals[0], rel=1e-15)


def test_public_signed_love_mean_is_invariant_to_draw_order(tmp_path: Path) -> None:
    first = np.array([1 / 300, 1 / 30, 0.1])
    regional = np.stack([first, 1 - first], axis=1)
    results = [_public_love(regional[list(order)]) for order in permutations(range(3))]
    values = results[0].samples["cover"][:, 0, 0]
    assert min(values) < 0 < max(values)
    expected = float(
        sum((Fraction.from_float(float(x)) for x in values), Fraction()) / 3
    )
    assert all(result.cover["mean"].iat[0, 0] == expected for result in results)
    saved = pd.read_csv(
        results[0].write(tmp_path / "signed-mean") / "cover_mean.csv", index_col=0
    )
    assert saved.iat[0, 0] == expected


def test_large_adjacent_draws_keep_representable_sd() -> None:
    lower = 1e308
    upper = float(np.nextafter(lower, np.inf))
    result = _summary([lower, upper])
    assert result["SD"].iat[0, 0] == pytest.approx(
        (upper - lower) / np.sqrt(2), rel=1e-15
    )


def test_overflow_recovery_budget_leaves_unresolved_values_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_lra.reconstruction import inputs

    monkeypatch.setattr(inputs, "SUMMARY_EXACT_WORK_BUDGET", 0)
    result = _summary([-1e308, 1e308])
    assert result["Q10"].isna().iat[0, 0]
    assert result["Q90"].isna().iat[0, 0]
    assert result["SD"].isna().iat[0, 0]
    assert _summary([1e308, 1e308])["mean"].isna().iat[0, 0]


def test_budget_refuses_all_affected_cells_independent_of_taxon_order(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_lra.reconstruction import inputs

    draws = np.array([[-1e308, -1e308], [1e308, 1e308]])[:, None, :]
    monkeypatch.setattr(inputs, "SUMMARY_EXACT_WORK_BUDGET", 8)
    for values in (draws, draws[:, :, ::-1]):
        result = _summary_frames(
            values, np.array([1.0]), ["first", "second"], include_sd=True
        )
        for name in ("Q10", "Q90", "SD"):
            assert result[name].isna().to_numpy().all()
    monkeypatch.setattr(inputs, "SUMMARY_EXACT_WORK_BUDGET", 12)
    result = _summary_frames(
        draws, np.array([1.0]), ["first", "second"], include_sd=True
    )
    for name in ("Q10", "Q90", "SD"):
        assert np.isfinite(result[name].to_numpy()).all()


@pytest.mark.skipif(
    np.finfo(np.longdouble).maxexp <= np.finfo(np.float64).maxexp,
    reason="host longdouble has no extended exponent range",
)
def test_extended_dtype_overflow_does_not_narrow_to_binary64() -> None:
    value = np.finfo(np.longdouble).max / np.longdouble(2)
    values = np.full((3, 1, 1), value, dtype=np.longdouble)
    assert np.isfinite(values).all()
    with np.errstate(over="ignore", invalid="ignore"):
        assert np.isinf(np.nanmean(values, axis=0)).all()
    result = _summary_frames(values, np.array([1.0]), ["taxon"], include_sd=True)
    assert result["mean"].isna().iat[0, 0]


def test_float32_overflow_also_refuses_binary64_reinterpretation() -> None:
    value = np.finfo(np.float32).max / np.float32(2)
    values = np.full((3, 1, 1), value, dtype=np.float32)
    assert np.isfinite(values).all()
    with np.errstate(over="ignore", invalid="ignore"):
        assert np.isinf(np.nanmean(values, axis=0)).all()
    result = _summary_frames(values, np.array([1.0]), ["taxon"], include_sd=True)
    assert result["mean"].isna().iat[0, 0]


def test_ordinary_finite_summaries_preserve_declared_rounding() -> None:
    values = np.random.default_rng(1701).normal(size=(40, 2, 3))
    result = _summary_frames(
        values, np.array([1.0, 2.0]), ["a", "b", "c"], include_sd=True
    )
    expected = np.array(
        [
            [
                float(
                    sum(
                        (Fraction.from_float(float(v)) for v in values[:, i, j]),
                        Fraction(),
                    )
                    / len(values)
                )
                for j in range(3)
            ]
            for i in range(2)
        ]
    )
    np.testing.assert_array_equal(result["mean"].to_numpy(), expected)
    np.testing.assert_array_equal(
        result["Q10"].to_numpy(), np.quantile(values, 0.1, axis=0, method="linear")
    )
    np.testing.assert_array_equal(
        result["Q90"].to_numpy(), np.quantile(values, 0.9, axis=0, method="linear")
    )
    np.testing.assert_array_equal(
        result["SD"].to_numpy(), np.std(values, axis=0, ddof=1)
    )
