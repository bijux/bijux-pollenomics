"""Require every supplied regional draw to have a corresponding LOVE repeat."""

from decimal import Decimal
from typing import Any

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.models.configuration import LoveConfig
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction.analytical import LOVEr, lov
from bijux_pollenomics_lra.reconstruction.optimized import LOVEoptim
from bijux_pollenomics_lra.workflows.local import run_love


def _inputs() -> tuple[pd.DataFrame, dict[str, Any], pd.DataFrame]:
    pollen = pd.DataFrame({"age": [0], "A": [9], "B": [1]})
    parameters = pd.DataFrame(
        {
            "Taxon": ["A", "B"],
            "ppe": [1.0, 1.0],
            "ppe.error": [0.0, 0.0],
            "fallspeed": [0.02, 0.03],
        }
    )
    inner = np.array([20.0, 40.0, 100.0, 500.0])
    outer = np.array([40.0, 100.0, 500.0, 100000.0])
    area = np.pi * (outer**2 - inner**2)
    rings = pd.DataFrame(
        {
            "inner": inner,
            "outer": outer,
            "mean": (inner + outer) / 2,
            "ring": area,
            "terrestrial": area * [0.0, 0.7, 0.9, 0.6],
        }
    )
    config = {
        "ppes": parameters,
        "fallspeed": parameters[["Taxon", "fallspeed"]],
        "dBasinLocal": 10.0,
        "dBasinRegional": 100,
        "tBasinRegional": "lake",
        "dwm": "lsm unstable",
        "error": False,
    }
    return pollen, config, rings


def _run(method: str, draws: object, repeats: int) -> np.ndarray:
    pollen, config, rings = _inputs()
    if method == "analytical":
        return LOVEr(
            pollen,
            pollen,
            config,
            rings,
            2,
            repeats=repeats,
            stochastic=False,
            rng=42,
            regional_cover_draws=draws,
            return_samples=True,
        )["samples"]
    return LOVEoptim(
        pollen,
        pollen,
        config,
        rings,
        2,
        repeats=repeats,
        stochastic=False,
        rng=42,
        regional_cover_draws=draws,
        return_samples=True,
        itermax=10,
    )["cover_samples"]


@pytest.mark.parametrize("method", ["analytical", "optimized"])
@pytest.mark.parametrize(
    "draws,repeats", [([[0.5, 0.5], [0.1, 0.9]], 1), ([[0.5, 0.5]], 2)]
)
def test_regional_draw_count_must_match_repeats(
    method: str, draws: object, repeats: int
) -> None:
    with pytest.raises(ValidationError, match="regional_cover_draws.*shape"):
        _run(method, draws, repeats)


@pytest.mark.parametrize("method", ["analytical", "optimized"])
def test_single_draw_vector_keeps_existing_numerical_behavior(method: str) -> None:
    vector = _run(method, [0.5, 0.5], 1)
    matrix = _run(method, [[0.5, 0.5]], 1)
    np.testing.assert_array_equal(vector, matrix)


@pytest.mark.parametrize("method", ["analytical", "optimized"])
def test_each_matching_regional_draw_produces_a_repeat(method: str) -> None:
    result = _run(method, [[0.5, 0.5], [0.1, 0.9]], 2)
    assert result.shape == (2, 2, 2)
    assert np.isfinite(result[:, 1, :]).all()


@pytest.mark.parametrize("method", ["analytical", "optimized"])
@pytest.mark.parametrize(
    "draw", [[0.0, 0.0], [0.2, 0.2], [0.8, 0.8], [20.0, 80.0], [0.500006, 0.500006]]
)
def test_direct_and_public_love_refuse_nonclosing_regional_draws(
    method: str, draw: list[float]
) -> None:
    with pytest.raises(ValidationError, match="closed fractions"):
        _run(method, [draw], 1)
    pollen, params, rings = _inputs()
    config = LoveConfig(method, "lake", 100, 10, 2, repeats=1, stochastic=False)
    with pytest.raises(ValidationError, match="closed fractions"):
        run_love(
            pollen, pollen, params["ppes"], rings, config, regional_cover_draws=[draw]
        )


@pytest.mark.parametrize("method", ["analytical", "optimized"])
@pytest.mark.parametrize(
    "draw", [[0.5, 0.5], [0.500004, 0.500004], [0.499996, 0.499996]]
)
def test_rounded_regional_draws_are_admitted(method: str, draw: list[float]) -> None:
    assert np.isfinite(_run(method, [draw], 1)[:, 1, :]).all()


def test_optimized_consumes_rounded_fractions_without_normalizing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_lra.reconstruction import optimized
    from bijux_pollenomics_lra.reconstruction.inputs import _regional_cover as original

    actual_cover: list[np.ndarray] = []

    def capture(*args: Any, **kwargs: Any) -> np.ndarray:
        result = original(*args, **kwargs)
        actual_cover.append(result.copy())
        return result

    monkeypatch.setattr(optimized, "_regional_cover", capture)
    _run("optimized", [[0.500004, 0.500004]], 1)
    np.testing.assert_array_equal(actual_cover[0], [0.500004, 0.500004])


@pytest.mark.parametrize("method", ["analytical", "optimized"])
@pytest.mark.parametrize("tiny", [Decimal("-1e-400"), Decimal("1e-400")])
def test_regional_draws_refuse_source_values_lost_to_underflow(
    method: str, tiny: Decimal
) -> None:
    with pytest.raises(ValidationError, match="rounded to zero"):
        _run(method, [[tiny, Decimal("1")]], 1)


@pytest.mark.parametrize("method", ["analytical", "optimized"])
def test_regional_draws_refuse_out_of_range_decimal_rounded_to_one(method: str) -> None:
    with pytest.raises(ValidationError, match="must contain fractions"):
        _run(method, [[Decimal("1.000000000000000000001"), 0]], 1)


def test_selector_checks_only_current_source_row(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_lra.reconstruction import inputs

    _, params, _ = _inputs()
    checked_sizes: list[int] = []
    original = inputs._validate_regional_source_bounds

    def record(source: object, values: np.ndarray) -> None:
        checked_sizes.append(np.asarray(source).size)
        original(source, values)

    monkeypatch.setattr(inputs, "_validate_regional_source_bounds", record)
    draws = np.tile([1.0, 0.0], (20, 1))
    for index in range(len(draws)):
        inputs._regional_cover(
            None, params["ppes"], {}, np.random.default_rng(2), False, draws, index
        )
    assert checked_sizes == [2] * 20


@pytest.mark.parametrize("method", ["analytical", "optimized"])
@pytest.mark.parametrize("columns", [["B", "A"], ["A", "A"], ["A", "C"], ["A", pd.NA]])
def test_labelled_regional_draws_refuse_incompatible_taxa(
    method: str, columns: list[object]
) -> None:
    with pytest.raises(ValidationError, match="taxon labels"):
        _run(method, pd.DataFrame([[0.8, 0.2]], columns=columns), 1)


@pytest.mark.parametrize("method", ["analytical", "optimized"])
def test_labelled_regional_draws_match_positional_arrays(method: str) -> None:
    labelled = _run(method, pd.DataFrame([[0.8, 0.2]], columns=["A", "B"]), 1)
    positional = _run(method, np.array([[0.8, 0.2]]), 1)
    np.testing.assert_array_equal(labelled, positional)


@pytest.mark.parametrize("method", ["analytical", "optimized"])
def test_labelled_regional_series_requires_taxon_order(method: str) -> None:
    ordered = _run(method, pd.Series([0.8, 0.2], index=["A", "B"]), 1)
    positional = _run(method, [0.8, 0.2], 1)
    np.testing.assert_array_equal(ordered, positional)
    with pytest.raises(ValidationError, match="taxon labels"):
        _run(method, pd.Series([0.8, 0.2], index=["B", "A"]), 1)


@pytest.mark.parametrize("name", ["sr", "alpha", "counts"])
def test_direct_lov_rejects_mislabelled_vectors(name: str) -> None:
    pollen, params, _ = _inputs()
    values = {"sr": [0.8, 0.2], "alpha": [1.0, 2.0], "counts": [9.0, 1.0]}
    supplied = pd.Series(values[name], index=["B", "A"])
    if name == "sr":
        with pytest.raises(ValidationError, match="taxon labels"):
            lov(pollen, supplied, params, stochastic=False)
    else:
        with pytest.raises(ValidationError, match="taxon labels"):
            lov(
                pollen,
                values["sr"],
                params,
                stochastic=False,
                alpha=supplied if name == "alpha" else None,
                counts=supplied if name == "counts" else None,
            )


def test_direct_lov_refuses_labels_without_named_pollen_axis() -> None:
    _, params, _ = _inputs()
    with pytest.raises(ValidationError, match="known taxon axis"):
        lov(
            np.array([0, 9, 1]),
            pd.Series([0.8, 0.2], index=["taxon_1", "taxon_2"]),
            params,
        )


def test_numeric_labels_follow_pollen_normalization_without_collisions() -> None:
    pollen, params, rings = _inputs()
    pollen.columns = ["age", 1, 2]
    params["ppes"]["Taxon"] = [1, 2]
    params["fallspeed"]["Taxon"] = [1, 2]
    config = LoveConfig("analytical", "lake", 100, 10, 2, repeats=1, stochastic=False)
    matched = pd.DataFrame([[0.8, 0.2]], columns=[1, 2])
    result = run_love(
        pollen, pollen, params["ppes"], rings, config, regional_cover_draws=matched
    )
    assert result.manifest.parameters["regional_draw_taxon_axis"] == "labelled-columns"
    duplicate = pd.DataFrame([[0.8, 0.2]], columns=[1, "1"])
    with pytest.raises(ValidationError, match="taxon labels"):
        run_love(
            pollen,
            pollen,
            params["ppes"],
            rings,
            config,
            regional_cover_draws=duplicate,
        )


def test_public_love_records_matching_regional_draw_axis() -> None:
    pollen, params, rings = _inputs()
    config = LoveConfig("analytical", "lake", 100, 10, 2, repeats=1, stochastic=False)
    draws = pd.DataFrame([[0.8, 0.2]], columns=["A", "B"])
    result = run_love(
        pollen, pollen, params["ppes"], rings, config, regional_cover_draws=draws
    )
    assert result.manifest.parameters["regional_draw_taxon_axis"] == "labelled-columns"
    with pytest.raises(ValidationError, match="taxon labels"):
        run_love(
            pollen,
            pollen,
            params["ppes"],
            rings,
            config,
            regional_cover_draws=draws[["B", "A"]],
        )


def test_optimized_local_count_draws_require_taxon_order() -> None:
    pollen, params, rings = _inputs()
    counts = pd.DataFrame([[9.0, 1.0]], columns=["A", "B"])
    regional = np.array([[0.8, 0.2]])

    def run(draws: object) -> np.ndarray:
        return LOVEoptim(
            pollen,
            pollen,
            params,
            rings,
            2,
            repeats=1,
            stochastic=False,
            rng=42,
            regional_cover_draws=regional,
            return_samples=True,
            itermax=10,
            local_count_draws=draws,
        )["cover_samples"]

    np.testing.assert_array_equal(run(counts), run(counts.to_numpy()))
    with pytest.raises(ValidationError, match="taxon labels"):
        run(counts[["B", "A"]])


@pytest.mark.parametrize("ownership", ["borrowed", "snapshot"])
def test_public_optimized_records_and_validates_count_axis(ownership: str) -> None:
    pollen, params, rings = _inputs()
    config = LoveConfig("optimized", "lake", 100, 10, 2, repeats=1, stochastic=False)
    counts = pd.DataFrame([[9.0, 1.0]], columns=["A", "B"])

    def run(draws: object) -> Any:
        return run_love(
            pollen,
            pollen,
            params["ppes"],
            rings,
            config,
            local_count_draws=draws,
            regional_cover_draws=np.array([[0.8, 0.2]]),
            replay_candidates=np.array([[0.5, 0.5]]),
            input_ownership=ownership,
        )

    if ownership == "snapshot":
        with pytest.raises(ValidationError, match="snapshot requires supported"):
            run(counts)
        return
    result = run(counts)
    assert (
        result.manifest.parameters["local_count_draw_taxon_axis"] == "labelled-columns"
    )
    with pytest.raises(ValidationError, match="taxon labels"):
        run(counts[["B", "A"]])
