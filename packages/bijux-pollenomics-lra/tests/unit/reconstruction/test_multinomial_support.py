"""Preserve the effective support of pollen multinomial draws."""

from __future__ import annotations

from contextlib import nullcontext
from typing import Any

import numpy as np
import pytest

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction.draws import (
    _multinomial_pollen_total,
    multidraw,
    rmultinom_reveals,
)


def test_integral_total_at_binary64_boundary_is_exact() -> None:
    values = np.array([1.0, float(2**53 - 1)])
    assert _multinomial_pollen_total(values) == 2**53
    draw = multidraw(values, rng=11)
    assert sum(int(value) for value in draw) == 2**53


@pytest.mark.parametrize("regional", [False, True])
def test_unrepresentable_integral_total_is_refused_before_rng(regional: bool) -> None:
    generator = np.random.default_rng(12)
    control = np.random.default_rng(12)
    with pytest.raises(ValidationError, match="cannot preserve exact float counts"):
        if regional:
            rmultinom_reveals(1, [1, 2**53], rng=generator)
        else:
            multidraw([1, 2**53], rng=generator)
    assert generator.random() == control.random()


def test_multinomial_sampler_range_and_single_support() -> None:
    largest_float_below_int64_limit = np.nextafter(float(2**63), 0.0)
    result = multidraw([0, largest_float_below_int64_limit], rng=12)
    assert sum(int(value) for value in result) == int(largest_float_below_int64_limit)
    with pytest.raises(ValidationError, match="supported range"):
        multidraw([0, 2**63], rng=12)


def test_fractional_counts_keep_near_integer_total_and_seeded_sampling() -> None:
    values = np.array([0.1, 0.9000000001])
    generator = np.random.default_rng(13)
    control = np.random.default_rng(13)
    expected = control.multinomial(1, values / values.sum())
    np.testing.assert_array_equal(multidraw(values, rng=generator), expected)
    assert generator.random() == control.random()
    with pytest.raises(ValidationError, match="positive integer"):
        multidraw([0.1, 0.8], rng=13)
    with pytest.raises(ValidationError, match="positive integer"):
        multidraw([2**53, 0.5], rng=13)


@pytest.mark.parametrize("regional", [False, True])
def test_fractional_exact_total_reaches_sampler_without_a_lost_trial(
    regional: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics_lra.reconstruction import draws

    values = [float(2**52), 0.5, 0.5, float(2**52 - 2)]
    recorded: list[int] = []
    generator = np.random.default_rng(11)

    class RecordingGenerator:
        def multinomial(
            self, n: int, probabilities: np.ndarray, size: int | None = None
        ) -> np.ndarray:
            recorded.append(n)
            return generator.multinomial(n, probabilities, size=size)

    monkeypatch.setattr(draws, "rng_from", lambda _rng: RecordingGenerator())
    if regional:
        rmultinom_reveals(1, values, rng=11)
    else:
        counts = multidraw(values, rng=11)
        assert sum(int(value) for value in counts) == 2**53 - 1
    assert recorded == [2**53 - 1]


@pytest.mark.parametrize("method", ["love", "reveals"])
def test_public_reconstructions_refuse_unrepresentable_multinomial_total(
    method: str,
) -> None:
    import pandas as pd

    from bijux_pollenomics_lra.models.configuration import LoveConfig, RevealsConfig
    from bijux_pollenomics_lra.workflows.local import run_love
    from bijux_pollenomics_lra.workflows.regional import run_reveals

    pollen = pd.DataFrame({"coordinate": [0], "A": [1], "B": [2**53]})
    params = pd.DataFrame(
        {
            "Taxon": ["A", "B"],
            "ppe": [1.0, 1.0],
            "ppe.error": [0.0, 0.0],
            "fallspeed": [0.02, 0.03],
        }
    )
    rings = pd.DataFrame(
        {"inner": [10.0, 100.0], "outer": [100.0, 1000.0], "mean": [55.0, 550.0]}
    )
    with pytest.raises(ValidationError, match="cannot preserve exact float counts"):
        if method == "love":
            run_love(
                pollen,
                pollen,
                params,
                rings,
                LoveConfig(
                    "analytical", "lake", 300, 10, 1, repeats=1, stochastic=True, seed=7
                ),
                regional_cover_draws=[[0.5, 0.5]],
            )
        else:
            run_reveals(
                pollen,
                params,
                RevealsConfig("lake", 300, iterations=1, stochastic=True, seed=7),
            )


@pytest.mark.parametrize("method", ["love", "reveals"])
def test_public_reconstructions_preserve_admitted_sampler_trials(
    method: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    import pandas as pd

    from bijux_pollenomics_lra.models.configuration import LoveConfig, RevealsConfig
    from bijux_pollenomics_lra.models.validation import rng_from
    from bijux_pollenomics_lra.reconstruction import draws
    from bijux_pollenomics_lra.workflows.local import run_love
    from bijux_pollenomics_lra.workflows.regional import run_reveals

    pollen = pd.DataFrame({"coordinate": [0], "A": [1], "B": [2**53 - 1]})
    params = pd.DataFrame(
        {
            "Taxon": ["A", "B"],
            "ppe": [1.0, 1.0],
            "ppe.error": [0.0, 0.0],
            "fallspeed": [0.02, 0.03],
        }
    )
    rings = pd.DataFrame(
        {"inner": [10.0, 100.0], "outer": [100.0, 1000.0], "mean": [55.0, 550.0]}
    )
    sampled: list[tuple[int, int]] = []

    class RecordingGenerator:
        def __init__(self, source: None | int | np.random.Generator) -> None:
            self.source = rng_from(source)

        def normal(self, *args: Any, **kwargs: Any) -> Any:
            return self.source.normal(*args, **kwargs)

        def multinomial(
            self, n: int, probabilities: np.ndarray, size: int | None = None
        ) -> np.ndarray:
            result = self.source.multinomial(n, probabilities, size=size)
            sampled.append((n, sum(int(value) for value in result.flat)))
            return result

    monkeypatch.setattr(draws, "rng_from", RecordingGenerator)
    if method == "love":
        run_love(
            pollen,
            pollen,
            params,
            rings,
            LoveConfig(
                "analytical", "lake", 300, 10, 1, repeats=1, stochastic=True, seed=7
            ),
            regional_cover_draws=[[0.5, 0.5]],
        )
    else:
        run_reveals(
            pollen,
            params,
            RevealsConfig("lake", 300, iterations=1, stochastic=True, seed=7),
        )
    assert sampled == [(2**53, 2**53)]


@pytest.mark.parametrize(
    "values",
    [[675.0, 1e-15], [675.0, 1e-15, 0.0], [0.0, 675.0, 1e-15], [1e-15, 675.0, 1e-15]],
)
@pytest.mark.parametrize("regional", [False, True])
def test_refuse_lost_effective_support_before_rng(
    values: list[float], regional: bool
) -> None:
    generator = np.random.default_rng(51)
    control = np.random.default_rng(51)
    with pytest.raises(ValidationError, match="support is lost"):
        if regional:
            rmultinom_reveals(3, values, rng=generator)
        else:
            multidraw(values, rng=generator)
    assert generator.random() == control.random()


@pytest.mark.parametrize("values", [[1e-15, 675.0], [20.0, 30.0, 50.0], [675.0, 0.0]])
@pytest.mark.parametrize("regional", [False, True])
def test_admitted_draws_preserve_numpy_seeded_sequence(
    values: list[float], regional: bool
) -> None:
    generator = np.random.default_rng(51)
    control = np.random.default_rng(51)
    total = float(np.sum(values))
    probabilities = np.asarray(values) / total
    expected: np.ndarray
    if regional:
        expected = (
            100 * control.multinomial(int(total), probabilities, size=3).T / total
        )
        actual = rmultinom_reveals(3, values, rng=generator)
    else:
        expected = control.multinomial(int(total), probabilities)
        actual = multidraw(values, rng=generator)
    np.testing.assert_array_equal(actual, expected)
    assert generator.random() == control.random()


def test_reveals_refuses_effective_support_loss_before_ppe_sampling() -> None:
    import pandas as pd

    from bijux_pollenomics_lra.reconstruction.regional import REVEALS

    generator = np.random.default_rng(51)
    control = np.random.default_rng(51)
    parameters = pd.DataFrame({"ppe": [1.0, 1.0], "ppe.error": [0.1, 0.1]})
    with pytest.raises(ValidationError, match="support is lost"):
        REVEALS(
            [0.0, 675.0, 1e-15], 2, parameters, deposition=[1.0, 1.0], rng=generator
        )
    assert generator.random() == control.random()


def test_analytical_love_refuses_effective_support_loss_before_ppe_sampling() -> None:
    import pandas as pd

    from bijux_pollenomics_lra.reconstruction.analytical import lov

    generator = np.random.default_rng(51)
    control = np.random.default_rng(51)
    pollen = pd.DataFrame({"age": [0], "A": [675.0], "B": [1e-15]})
    parameters = {
        "ppes": pd.DataFrame(
            {
                "Taxon": ["A", "B"],
                "fallspeed": [0.03, 0.04],
                "ppe": [1.0, 1.0],
                "ppe.error": [0.1, 0.1],
            }
        ),
        "error": True,
    }
    with pytest.raises(ValidationError, match="support is lost"):
        lov(pollen, [0.1, 0.1], parameters, rng=generator)
    assert generator.random() == control.random()


@pytest.mark.parametrize("optimized", [False, True])
def test_love_wrappers_refuse_effective_support_loss_before_rng(
    optimized: bool,
) -> None:
    from bijux_pollenomics_lra.reconstruction.analytical import LOVEr
    from bijux_pollenomics_lra.reconstruction.optimized import LOVEoptim
    from bijux_pollenomics_lra.resources.examples import load_love_example

    local, regional, parameters, rings = load_love_example()
    local.iloc[0, 1:] = [675.0, 1e-15, *([0.0] * (len(local.columns) - 3))]
    parameters = dict(parameters)
    parameters["error"] = True
    generator = np.random.default_rng(51)
    control = np.random.default_rng(51)
    warning = (
        pytest.warns(UserWarning, match="Terrestrial area")
        if optimized
        else nullcontext()
    )
    with warning, pytest.raises(ValidationError, match="support is lost"):
        function = LOVEoptim if optimized else LOVEr
        function(
            local,
            regional,
            parameters,
            rings,
            10,
            repeats=1,
            stochastic=True,
            rng=generator,
            regional_cover_draws=np.full((1, len(local.columns) - 1), 0.1),
        )
    assert generator.random() == control.random()


@pytest.mark.parametrize("mode", ["supplied", "callback", "deterministic"])
def test_reveals_alternative_draw_paths_do_not_use_default_multinomial(
    mode: str,
) -> None:
    import pandas as pd

    from bijux_pollenomics_lra.reconstruction.regional import REVEALS

    parameters = pd.DataFrame({"ppe": [1.0, 1.0], "ppe.error": [0.0, 0.0]})
    options: dict[str, Any] = {"ppe_draws": np.ones((1, 2)), "return_samples": True}
    if mode == "supplied":
        options["pollen_draws"] = np.array([[100.0, 0.0]])
    elif mode == "callback":
        options["pollenfun"] = lambda **_: np.array([100.0, 0.0])
    else:
        options["stochastic"] = False
    result = REVEALS(
        [0.0, 675.0, 1e-15], 1, parameters, deposition=[1.0, 1.0], **options
    )
    assert result["samples"].shape == (1, 2)


@pytest.mark.parametrize("regional", [False, True])
def test_trailing_zero_cannot_receive_implicit_residual(regional: bool) -> None:
    values = [111111111111111, 888888888888889, 0]
    generator = np.random.default_rng(33)
    control = np.random.default_rng(33)
    with pytest.raises(ValidationError, match="Zero.*support"):
        if regional:
            rmultinom_reveals(1, values, rng=generator)
        else:
            multidraw(values, rng=generator)
    assert generator.random() == control.random()


def test_fractional_reveals_total_below_trial_refuses_before_sampling() -> None:
    generator = np.random.default_rng(33)
    control = np.random.default_rng(33)
    with pytest.raises(ValidationError, match="percentage"):
        rmultinom_reveals(1, [1 - 8e-9, 0], rng=generator)
    assert generator.random() == control.random()
    assert sum(multidraw([1 - 8e-9, 0], rng=33)) == 1


def test_large_exact_total_certain_category_stays_at_100_percent() -> None:
    result = rmultinom_reveals(1, [27341722554553736, 0], rng=3)
    np.testing.assert_array_equal(result[:, 0], [100.0, 0.0])


def test_reveals_refuses_fractional_percentage_before_ppe_sampling() -> None:
    import pandas as pd

    from bijux_pollenomics_lra.reconstruction.regional import REVEALS

    generator = np.random.default_rng(33)
    control = np.random.default_rng(33)
    parameters = pd.DataFrame({"ppe": [1.0, 1.0], "ppe.error": [0.1, 0.1]})
    with pytest.raises(ValidationError, match="percentage"):
        REVEALS([0.0, 1 - 8e-9, 0.0], 1, parameters, deposition=[1, 1], rng=generator)
    assert generator.random() == control.random()


def test_regional_love_refuses_fractional_percentage_before_ppe_sampling() -> None:
    from bijux_pollenomics_lra.reconstruction.analytical import _prepared_regional_cover
    from bijux_pollenomics_lra.reconstruction.preparation import (
        PreparedAnalyticalInputs,
    )

    prepared = PreparedAnalyticalInputs(
        local_counts=np.array([1.0, 1.0]),
        regional_counts=np.array([1 - 8e-9, 0.0]),
        ppe_means=np.array([1.0, 1.0]),
        ppe_errors=np.array([0.1, 0.1]),
        regional_deposition=np.array([1.0, 1.0]),
        local_error=True,
    )
    generator = np.random.default_rng(33)
    control = np.random.default_rng(33)
    with pytest.raises(ValidationError, match="percentage"):
        _prepared_regional_cover(prepared, generator, True)
    assert generator.random() == control.random()


@pytest.mark.parametrize("values", [[0, 7, 0], [7, 0, 0], [0, 0, 7]])
def test_single_positive_taxon_preserves_axis_and_fixed_total(
    values: list[int],
) -> None:
    local = multidraw(values, rng=19)
    regional = rmultinom_reveals(5, values, rng=19)
    assert local.tolist() == values
    assert regional.shape == (3, 5)
    for index, value in enumerate(values):
        np.testing.assert_array_equal(regional[index], np.full(5, 100 if value else 0))
    np.testing.assert_array_equal(regional.sum(axis=0), np.full(5, 100))


@pytest.mark.parametrize("regional", [False, True])
def test_zero_total_is_refused_without_consuming_randomness(regional: bool) -> None:
    generator = np.random.default_rng(51)
    control = np.random.default_rng(51)
    with pytest.raises(ValidationError):
        if regional:
            rmultinom_reveals(4, [0, 0, 0], rng=generator)
        else:
            multidraw([0, 0, 0], rng=generator)
    assert generator.random() == control.random()
