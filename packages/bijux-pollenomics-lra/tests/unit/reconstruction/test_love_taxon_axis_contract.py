"""LOVE preparation retains declared identities instead of column-position guesses."""

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.models.configuration import LoveConfig, RevealsConfig
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.optimization.solver import ReplayOptimizer
from bijux_pollenomics_lra.reconstruction import inputs
from bijux_pollenomics_lra.reconstruction.analytical import LOVEr
from bijux_pollenomics_lra.reconstruction.optimized import LOVEoptim
from bijux_pollenomics_lra.resources.examples import load_love_example
from bijux_pollenomics_lra.workflows.local import run_love
from bijux_pollenomics_lra.workflows.love_preparation import _prepare_love_params
from bijux_pollenomics_lra.workflows.regional import run_reveals


def test_labelled_fall_speed_series_aligns_to_declared_taxa() -> None:
    speed = pd.Series([0.02, 0.01], index=["B", "A"])
    actual, names = inputs._fallspeeds({"fallspeed": speed}, ["A", "B"])
    assert names == ["A", "B"]
    np.testing.assert_array_equal(actual, [0.01, 0.02])
    positional, _ = inputs._fallspeeds({"fallspeed": [0.02, 0.01]}, ["A", "B"])
    np.testing.assert_array_equal(positional, [0.02, 0.01])


@pytest.mark.parametrize("first", ["Taxon", "fallspeed"])
def test_fall_speed_table_refuses_conflicting_taxon_axes(first: str) -> None:
    table = pd.DataFrame(
        {"Taxon": ["B", "A"], "fallspeed": [0.01, 0.02]},
        index=pd.Index(["A", "B"], name="owner"),
    )
    with pytest.raises(ValidationError, match="conflict"):
        inputs._fallspeeds(
            {"fallspeed": table[[first, *[c for c in table if c != first]]]}, ["A", "B"]
        )


def test_agreeing_index_and_taxon_column_are_resolved_by_identity() -> None:
    table = pd.DataFrame(
        {"Taxon": ["B", "A"], "fallspeed": [0.02, 0.01]},
        index=pd.Index(["B", "A"], name="owner"),
    )
    actual, names = inputs._fallspeeds({"fallspeed": table}, ["A", "B"])
    assert names == ["A", "B"]
    np.testing.assert_array_equal(actual, [0.01, 0.02])


def test_reordered_fall_speed_table_uses_explicit_taxon_column() -> None:
    table = pd.DataFrame({"fallspeed": [0.02, 0.01], "Taxon": ["B", "A"]})
    actual, names = inputs._fallspeeds({"fallspeed": table}, ["A", "B"])
    assert names == ["A", "B"]
    np.testing.assert_array_equal(actual, [0.01, 0.02])


@pytest.mark.parametrize("index", [["A", "A"], ["A", "C"]])
def test_fall_speed_series_refuses_duplicate_or_missing_taxon(index: list[str]) -> None:
    with pytest.raises(ValidationError):
        inputs._fallspeeds(
            {"fallspeed": pd.Series([0.01, 0.02], index=index)}, ["A", "B"]
        )


def test_ppe_named_taxon_index_does_not_collide_with_parameter_column() -> None:
    params = pd.DataFrame(
        {"ppe": [1.0, 2.0], "ppe.error": [0.0, 0.0], "fallspeed": [0.01, 0.02]},
        index=pd.Index(["A", "B"], name="ppe"),
    )
    result = _prepare_love_params(
        params, ["A", "B"], LoveConfig("analytical", "lake", 300, 12.9, 2)
    )
    assert result["ppes"]["Taxon"].tolist() == ["A", "B"]
    assert result["ppes"]["ppe"].tolist() == [1.0, 2.0]


def test_regional_cover_uses_declared_means_not_coordinate_suffix(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    result = pd.DataFrame({"age.mean": [100.0], "A.mean": [70.0], "B.mean": [30.0]})
    monkeypatch.setattr(inputs, "REVEALSinR", lambda *_args, **_kwargs: result)
    ppe = pd.DataFrame(index=["A", "B"])
    actual = inputs._regional_cover(
        pd.DataFrame({"age.mean": [100], "A": [7], "B": [3]}),
        ppe,
        {"dBasinRegional": 300},
        np.random.default_rng(1),
        False,
        None,
        0,
    )
    np.testing.assert_allclose(actual, [0.7, 0.3])


def test_regional_cover_refuses_duplicate_output_taxon_columns(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    result = pd.DataFrame([[100.0, 70.0, 30.0]], columns=["A.mean", "A.mean", "B.mean"])
    monkeypatch.setattr(inputs, "REVEALSinR", lambda *_args, **_kwargs: result)
    with pytest.raises(ValidationError, match="unique taxon means"):
        inputs._regional_cover(
            pd.DataFrame({"A.mean": [100], "A": [7], "B": [3]}),
            pd.DataFrame(index=["A", "B"]),
            {"dBasinRegional": 300},
            np.random.default_rng(1),
            False,
            None,
            0,
        )


def test_regional_cover_preserves_dotted_taxon_names(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    result = pd.DataFrame(
        {"age.mean": [100.0], "A.mean.mean": [70.0], "B.c.mean": [30.0]}
    )
    monkeypatch.setattr(inputs, "REVEALSinR", lambda *_args, **_kwargs: result)
    actual = inputs._regional_cover(
        pd.DataFrame({"age.mean": [100], "A.mean": [7], "B.c": [3]}),
        pd.DataFrame(index=["A.mean", "B.c"]),
        {"dBasinRegional": 300},
        np.random.default_rng(1),
        False,
        None,
        0,
    )
    np.testing.assert_allclose(actual, [0.7, 0.3])


def test_reveals_accepts_parameter_index_named_like_parameter() -> None:
    _local, regional, bundle, _rings = load_love_example()
    params = bundle["ppes"]
    indexed = params.set_index("Taxon").rename_axis("ppe")
    config = RevealsConfig("lake", 300, iterations=1, stochastic=False)
    expected = run_reveals(regional, params, config)
    actual = run_reveals(regional, indexed, config)
    pd.testing.assert_frame_equal(actual.table, expected.table)


@pytest.mark.parametrize("method", ["analytical", "optimized"])
def test_public_love_keeps_dotted_coordinate_and_named_ppe_index(method: str) -> None:
    local, regional, bundle, rings = load_love_example()
    params = bundle["ppes"]
    renamed_local = local.rename(columns={local.columns[0]: "age.mean"})
    renamed_regional = regional.rename(columns={regional.columns[0]: "age.mean"})
    indexed = params.set_index("Taxon").rename_axis("ppe")
    config = LoveConfig(method, "lake", 300, 12.9, 10, repeats=2, stochastic=False)
    options = (
        {"replay_candidates": np.array([np.full(10, 0.5), np.linspace(0.1, 0.9, 10)])}
        if method == "optimized"
        else {}
    )
    if method == "optimized":
        with pytest.warns(UserWarning, match="Terrestrial"):
            expected = run_love(local, regional, params, rings, config, **options)
        with pytest.warns(UserWarning, match="Terrestrial"):
            actual = run_love(
                renamed_local, renamed_regional, indexed, rings, config, **options
            )
    else:
        expected = run_love(local, regional, params, rings, config, **options)
        actual = run_love(
            renamed_local, renamed_regional, indexed, rings, config, **options
        )
    np.testing.assert_allclose(actual.cover["mean"], expected.cover["mean"])


@pytest.mark.parametrize("method", ["analytical", "optimized"])
@pytest.mark.parametrize("as_table", [False, True])
def test_low_level_love_aligns_reordered_labelled_fall_speeds(
    method: str, as_table: bool
) -> None:
    local, regional, bundle, rings = load_love_example()
    ppe = bundle["ppes"]
    speeds = pd.Series(ppe["fallspeed"].to_numpy(), index=ppe["Taxon"])

    def evaluate(value: pd.Series | pd.DataFrame) -> dict:
        params = {**bundle, "fallspeed": value, "error": False}
        if method == "optimized":
            with pytest.warns(UserWarning, match="Terrestrial"):
                return LOVEoptim(
                    local,
                    regional,
                    params,
                    rings,
                    10,
                    repeats=2,
                    stochastic=False,
                    optimizer=ReplayOptimizer(
                        np.array([np.full(10, 0.5), np.linspace(0.1, 0.9, 10)])
                    ),
                )
        return LOVEr(local, regional, params, rings, 10, repeats=2, stochastic=False)

    canonical = speeds.to_frame("fallspeed") if as_table else speeds
    expected = evaluate(canonical)
    actual = evaluate(canonical.iloc[::-1])
    if method == "analytical":
        pd.testing.assert_frame_equal(actual["Mean"], expected["Mean"])
    else:
        pd.testing.assert_frame_equal(
            actual["cover"]["mean"], expected["cover"]["mean"]
        )
