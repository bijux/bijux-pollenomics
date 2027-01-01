from __future__ import annotations

from functools import partial
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import bijux_pollenomics_lra as lra
from bijux_pollenomics_lra.models.configuration import RevealsConfig
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.validation import (
    LANDCLIM_II_GPM_ANALYTICAL_FALL_SPEED_PROFILE,
)
from bijux_pollenomics_lra.reconstruction.draws import (
    maher_counts,
    multidraw,
    rMaher,
    rmultinom_reveals,
    rnorm_reveals,
)
from bijux_pollenomics_lra.reconstruction.regional import (
    REVEALS,
    REVEALSinR,
    reveals_cover,
)
from bijux_pollenomics_lra.resources.examples import (
    DATASETS,
    load_dataset,
    load_love_example,
)
from bijux_pollenomics_lra.workflows.regional import run_reveals


def test_source_compatible_api_is_complete() -> None:
    assert callable(lra.run_reveals)
    assert callable(lra.run_love)
    assert not hasattr(lra, "REVEALS")
    assert not hasattr(lra, "LOVEr")


@pytest.mark.parametrize("name", DATASETS)
def test_bundled_datasets_are_fresh(name: str) -> None:
    first = load_dataset(name)
    second = load_dataset(name)
    assert first is not second
    assert first.keys() == second.keys()


def test_reveals_closed_form_and_scale_invariance() -> None:
    pollen = np.array([20.0, 30.0, 50.0])
    productivity = np.array([1.0, 2.0, 3.0])
    deposition = np.array([0.2, 0.3, 0.5])
    expected = (
        100
        * (pollen / (productivity * deposition))
        / np.sum(pollen / (productivity * deposition))
    )
    np.testing.assert_array_equal(
        reveals_cover(pollen, productivity, deposition), np.round(expected, 3)
    )
    np.testing.assert_array_equal(
        reveals_cover(10 * pollen, 8 * productivity, deposition),
        np.round(expected, 3),
    )


def test_reveals_productivity_sensitivity_against_exact_two_taxon_controls() -> None:
    pollen = [3.0, 2.0]
    deposition = [1.0, 2.0]
    baseline = reveals_cover(pollen, [2.0, 4.0], deposition, round_digits=None) / 100
    doubled_cereal = (
        reveals_cover(pollen, [4.0, 4.0], deposition, round_digits=None) / 100
    )
    doubled_other = (
        reveals_cover(pollen, [2.0, 8.0], deposition, round_digits=None) / 100
    )
    np.testing.assert_allclose(baseline, [6 / 7, 1 / 7], rtol=0, atol=1e-15)
    np.testing.assert_allclose(doubled_cereal, [3 / 4, 1 / 4], rtol=0, atol=1e-15)
    np.testing.assert_allclose(doubled_other, [12 / 13, 1 / 13], rtol=0, atol=1e-15)
    assert doubled_cereal[0] / doubled_cereal[1] == pytest.approx(3)
    h = 1e-5
    above = (
        reveals_cover(pollen, [2 * np.exp(h), 4], deposition, round_digits=None)[0]
        / 100
    )
    below = (
        reveals_cover(pollen, [2 * np.exp(-h), 4], deposition, round_digits=None)[0]
        / 100
    )
    assert (above - below) / (2 * h) == pytest.approx(-6 / 49, abs=1e-10)
    np.testing.assert_array_equal(
        reveals_cover([0, 2], [2, 4], deposition, round_digits=None), [0, 100]
    )


def test_reveals_supplied_draws_and_sample_sd() -> None:
    count_draws = np.array([[20, 30, 50], [30, 20, 50], [40, 10, 50]], dtype=float)
    ppe_draws = np.array([[1, 2, 3], [2, 2, 3], [1, 3, 4]], dtype=float)
    params = pd.DataFrame({"ppe": [1, 2, 3], "ppe.error": [0.1, 0.2, 0.3]})
    deposition = np.array([0.2, 0.3, 0.5])
    result = REVEALS(
        [100, 20, 30, 50],
        3,
        params,
        deposition=deposition,
        ppe_draws=ppe_draws,
        pollen_draws=count_draws,
        return_samples=True,
    )
    expected = np.array(
        [
            reveals_cover(counts, productivity, deposition)
            for counts, productivity in zip(count_draws, ppe_draws, strict=True)
        ]
    )
    np.testing.assert_array_equal(result["samples"], expected)
    np.testing.assert_allclose(result["sdsim"], np.std(expected, axis=0, ddof=1))
    np.testing.assert_allclose(result["q10sim"], np.quantile(expected, 0.1, axis=0))


def test_reveals_signed_zero_ppe_uncertainty_preserves_seeded_results() -> None:
    params = pd.DataFrame({"ppe": [1.0, 2.0], "ppe.error": [0.0, 0.2]})
    signed = params.copy(deep=True)
    signed.loc[0, "ppe.error"] = -0.0
    positive_rng = np.random.default_rng(523)
    negative_rng = np.random.default_rng(523)
    positive = REVEALS(
        [100, 40, 60],
        8,
        params,
        deposition=[0.2, 0.3],
        rng=positive_rng,
        return_samples=True,
    )
    negative = REVEALS(
        [100, 40, 60],
        8,
        signed,
        deposition=[0.2, 0.3],
        rng=negative_rng,
        return_samples=True,
    )
    np.testing.assert_array_equal(negative["samples"], positive["samples"])
    assert negative_rng.bit_generator.state == positive_rng.bit_generator.state
    assert negative_rng.random() == positive_rng.random()
    assert np.signbit(signed.loc[0, "ppe.error"])
    assert not np.signbit(params.loc[0, "ppe.error"])


@pytest.mark.parametrize("draw_name", ["ppe_draws", "pollen_draws"])
def test_low_level_reveals_refuses_unbound_labelled_draws(draw_name: str) -> None:
    draws = pd.DataFrame([[0.2, 0.8]], columns=["B", "A"])
    with pytest.raises(ValidationError, match="known taxon axis"):
        REVEALS(
            [0, 1, 2],
            1,
            [[1, 0], [1, 0]],
            deposition=[1, 1],
            ppe_draws=draws if draw_name == "ppe_draws" else None,
            pollen_draws=draws if draw_name == "pollen_draws" else None,
        )


def test_reveals_batch_preserves_rng_order_inputs_and_scalar_equation() -> None:
    params = pd.DataFrame({"ppe": [1.0, 2.0, 3.0], "ppe.error": [0.1, 0.2, 0.3]})
    deposition = np.array([0.2, 0.3, 0.5])
    generator = np.random.default_rng(42)
    actual = REVEALS(
        [100, 20, 30, 50],
        8,
        params,
        deposition=deposition,
        rng=generator,
        return_samples=True,
    )

    expected_generator = np.random.default_rng(42)
    expected = []
    for _ in range(8):
        productivity = rnorm_reveals(
            3,
            params["ppe"].to_numpy(),
            params["ppe.error"].to_numpy(),
            rng=expected_generator,
        )
        counts = rmultinom_reveals(
            n=1,
            pollen=[20, 30, 50],
            rng=expected_generator,
        ).reshape(-1)
        expected.append(reveals_cover(counts, productivity, deposition))

    np.testing.assert_array_equal(actual["samples"], np.asarray(expected))
    assert generator.bit_generator.state == expected_generator.bit_generator.state

    supplied_pollen = np.array(
        [
            [20, 30, 50],
            [30, 20, 50],
            [40, 10, 50],
            [50, 20, 30],
            [15, 35, 50],
            [10, 50, 40],
            [45, 25, 30],
            [35, 40, 25],
        ],
        dtype=float,
    )
    supplied_ppe = np.tile(params["ppe"].to_numpy(), (8, 1))
    pollen_before = supplied_pollen.copy()
    ppe_before = supplied_ppe.copy()
    supplied = REVEALS(
        [100, 20, 30, 50],
        8,
        params,
        deposition=deposition,
        ppe_draws=supplied_ppe,
        pollen_draws=supplied_pollen,
        return_samples=True,
    )
    scalar = np.asarray(
        [
            reveals_cover(counts, productivity, deposition)
            for counts, productivity in zip(supplied_pollen, supplied_ppe, strict=True)
        ]
    )
    np.testing.assert_array_equal(supplied["samples"], scalar)
    np.testing.assert_array_equal(supplied_pollen, pollen_before)
    np.testing.assert_array_equal(supplied_ppe, ppe_before)


def test_supplied_reveals_draws_preserve_chunk_and_request_order() -> None:
    params = pd.DataFrame({"ppe": [1.0, 2.0, 3.0], "ppe.error": [0.0, 0.0, 0.0]})
    pollen = np.array(
        [[20.0, 30.0, 50.0], [10.0, 20.0, 70.0], [50.0, 10.0, 40.0], [30.0, 50.0, 20.0]]
    )
    ppe = np.array([[1.0, 2.0, 3.0], [2.0, 2.0, 3.0], [1.0, 3.0, 3.0], [1.0, 2.0, 4.0]])
    deposition = np.array([0.2, 0.3, 0.5])

    def evaluate(indices: list[int]) -> np.ndarray:
        return REVEALS(
            [100, 20, 30, 50],
            len(indices),
            params,
            deposition=deposition,
            pollen_draws=pollen[indices],
            ppe_draws=ppe[indices],
            return_samples=True,
        )["samples"]

    whole = evaluate([0, 1, 2, 3])
    np.testing.assert_array_equal(
        whole, np.concatenate((evaluate([0]), evaluate([1, 2]), evaluate([3])))
    )
    order = [2, 0, 3, 1]
    np.testing.assert_array_equal(evaluate(order), whole[order])
    scalar = np.array([reveals_cover(pollen[i], ppe[i], deposition) for i in range(4)])
    np.testing.assert_array_equal(whole, scalar)


def test_reveals_batch_preserves_callback_order() -> None:
    events: list[str] = []

    def ppe_callback(n: int, mean: np.ndarray, error: np.ndarray) -> np.ndarray:
        del n, error
        events.append("ppe")
        return mean

    def pollen_callback(*, n: int, pollen: np.ndarray) -> np.ndarray:
        del n
        events.append("pollen")
        return pollen

    REVEALS(
        [1, 20, 30],
        3,
        pd.DataFrame({"ppe": [1, 2], "ppe.error": [0, 0]}),
        ppefun=ppe_callback,
        deposition=[0.2, 0.3],
        pollenfun=pollen_callback,
    )
    assert events == ["ppe", "pollen"] * 3


@pytest.mark.parametrize("invalid", [[0, 2], [-1, 2], [float("nan"), 2], [1], [[1, 2]]])
def test_invalid_ppe_callback_never_invokes_pollen_for_that_repeat(
    invalid: object,
) -> None:
    calls: list[str] = []
    values = iter(([1, 2], invalid))

    def ppe_callback(*_args: object) -> object:
        calls.append("ppe")
        return next(values)

    def pollen_callback(*, n: int, pollen: np.ndarray) -> np.ndarray:
        del n
        calls.append("pollen")
        return pollen

    with pytest.raises(ValidationError):
        REVEALS(
            [1, 20, 30],
            2,
            pd.DataFrame({"ppe": [1, 2], "ppe.error": [0, 0]}),
            deposition=[0.2, 0.3],
            ppefun=ppe_callback,
            pollenfun=pollen_callback,
        )
    assert calls == ["ppe", "pollen", "ppe"]


def test_invalid_explicit_ppe_draw_refuses_before_pollen_callback() -> None:
    calls: list[int] = []

    def pollen_callback(*, n: int, pollen: np.ndarray) -> np.ndarray:
        calls.append(n)
        return pollen

    with pytest.raises(ValidationError):
        REVEALS(
            [1, 20, 30],
            2,
            pd.DataFrame({"ppe": [1, 2], "ppe.error": [0, 0]}),
            deposition=[0.2, 0.3],
            ppe_draws=[[1, 2], [0, 2]],
            pollenfun=pollen_callback,
        )
    assert calls == [1]


def test_invalid_builtin_ppe_draw_refuses_before_pollen_callback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_lra.reconstruction import regional

    calls: list[int] = []
    monkeypatch.setattr(regional, "rnorm_reveals", lambda *_args, **_kwargs: [0, 2])

    def pollen_callback(*, n: int, pollen: np.ndarray) -> np.ndarray:
        calls.append(n)
        return pollen

    with pytest.raises(ValidationError, match="strictly positive"):
        REVEALS(
            [1, 20, 30],
            2,
            pd.DataFrame({"ppe": [1, 2], "ppe.error": [0, 0]}),
            deposition=[0.2, 0.3],
            pollenfun=pollen_callback,
        )
    assert calls == []


def test_single_draw_sd_and_callbacks() -> None:
    params = pd.DataFrame({"ppe": [1, 2], "ppe.error": [0, 0]})
    result = REVEALS(
        [1, 20, 30],
        1,
        params,
        deposition=[0.2, 0.3],
        ppefun=lambda n, mean, sd: mean,
        pollenfun=lambda n, pollen: pollen,
    )
    assert np.isnan(result["sdsim"]).all()


def test_multidraw_rejects_overflowing_total_without_consuming_rng() -> None:
    rng = np.random.default_rng(12)
    control = np.random.default_rng(12)
    with pytest.raises(ValidationError, match="total must be finite"):
        multidraw([1e308, 1e308], rng=rng)
    assert rng.random() == control.random()


@pytest.mark.parametrize("sampler", [rmultinom_reveals, maher_counts])
def test_regional_samplers_refuse_overflowing_total_before_rng(sampler: object) -> None:
    rng = np.random.default_rng(12)
    control = np.random.default_rng(12)
    with pytest.raises(ValidationError, match="total must be finite"):
        sampler(n=1, pollen=[1e308, 1e308], rng=rng)  # type: ignore[operator]
    assert rng.random() == control.random()


def test_reveals_rejects_overflowing_multinomial_before_using_rng() -> None:
    rng = np.random.default_rng(12)
    control = np.random.default_rng(12)
    params = pd.DataFrame({"ppe": [1, 1], "ppe.error": [0.1, 0.1]})
    with pytest.raises(ValidationError, match="total must be finite"):
        REVEALS([0, 1e308, 1e308], 1, params, deposition=[1, 1], rng=rng)
    assert rng.random() == control.random()


def test_public_reveals_retains_deterministic_large_count_normalization() -> None:
    _, regional, params, _ = load_love_example()
    regional.iloc[:, 1:] = 1e308
    with np.errstate(over="ignore"):
        result = run_reveals(
            regional,
            params["ppes"],
            RevealsConfig("lake", 300, iterations=2, stochastic=False),
        )
        with pytest.raises(ValidationError, match="total must be finite"):
            run_reveals(
                regional,
                params["ppes"],
                RevealsConfig("lake", 300, iterations=2, stochastic=True),
            )
    assert np.isfinite(result.table.filter(regex=r"\.mean$").to_numpy()).all()


def test_maher_preserves_finite_large_count_total() -> None:
    result = maher_counts(1, [1e200, 1e200], rng=1)
    np.testing.assert_allclose(result, [50, 50], rtol=1e-15, atol=0)


def test_maher_refuses_tiny_total_before_advancing_rng() -> None:
    rng = np.random.default_rng(10)
    control = np.random.default_rng(10)
    with pytest.raises(ValidationError, match="too small"):
        maher_counts(pollen=[1e-160, 1e-160], rng=rng)
    assert rng.random() == control.random()


def test_maher_refuses_unresolved_draw_after_sampling() -> None:
    total = float(np.sqrt(np.finfo(float).tiny))
    rng = np.random.default_rng(755)
    control = np.random.default_rng(755)
    with (
        np.errstate(over="raise", invalid="raise"),
        pytest.raises(ValidationError, match="numerically unresolved"),
    ):
        maher_counts(pollen=[total / 2, total / 2], rng=rng)
    control.normal(size=2)
    assert rng.random() == control.random()


def test_maher_zero_count_is_nonnegative_in_reveals_callback() -> None:
    assert maher_counts(pollen=[0, 675], rng=10)[0] == 0
    assert maher_counts(pollen=[0, 675], rng=1)[0] > 0
    result = REVEALS(
        [0, 0, 675],
        1,
        pd.DataFrame({"ppe": [1, 1], "ppe.error": [0, 0]}),
        deposition=[0.2, 0.3],
        pollenfun=partial(maher_counts, rng=10),
        ppe_draws=[[1, 1]],
        return_samples=True,
    )
    np.testing.assert_array_equal(result["samples"], [[0, 100]])


@pytest.mark.parametrize("first", [1e-10, 1e-20])
def test_maher_preserves_small_positive_negative_tail(first: float) -> None:
    from decimal import Decimal, localcontext

    total = float(np.sum([first, 675.0]))
    proportion = float(first / total)
    normal = float(np.random.default_rng(10).normal(size=2)[0])
    with localcontext() as context:
        context.prec = 120
        p = Decimal.from_float(proportion)
        n = Decimal.from_float(total)
        z = Decimal.from_float(normal)
        root = (p * (1 - p) / n + z * z / (4 * n * n)).sqrt()
        expected = float(100 * (p + z * z / (2 * n) + z * root) / (1 + z * z / n))
    actual = maher_counts(pollen=[first, 675], rng=10)[0]
    assert actual > 0
    assert actual == pytest.approx(expected, rel=1e-12, abs=0)


def test_maher_preserves_positive_counts_and_generator_sequence() -> None:
    counts = np.array([1.0, 99.0])
    expected_rng = np.random.default_rng(10)
    z = expected_rng.normal(size=2)
    p = counts / counts.sum()
    total = counts.sum()
    numerator = (
        p
        + z**2 / (2 * total)
        + z * np.sqrt(p * (1 - p) / total + z**2 / (4 * total**2))
    )
    expected = 100 * numerator / (1 + z**2 / total)
    actual_rng = np.random.default_rng(10)
    np.testing.assert_array_equal(maher_counts(pollen=counts, rng=actual_rng), expected)
    assert actual_rng.random() == expected_rng.random()


@pytest.mark.parametrize("seed", [4, 42])
@pytest.mark.parametrize(
    "counts", [[0.0, 1e200], [1.0, 1e200], [1e-20, 1e200], [1e-100, 1e200]]
)
def test_maher_preserves_small_representable_large_total_result(
    counts: list[float], seed: int
) -> None:
    from decimal import Decimal, localcontext

    normals = np.random.default_rng(seed).normal(size=2)
    with localcontext() as context:
        context.prec = 800
        values = [Decimal.from_float(value) for value in counts]
        total = sum(values)
        expected = []
        for value, normal in zip(values, normals, strict=True):
            z = Decimal.from_float(float(normal))
            p = value / total
            root = (p * (1 - p) / total + z * z / (4 * total * total)).sqrt()
            expected.append(
                float(100 * (p + z * z / (2 * total) + z * root) / (1 + z * z / total))
            )
    np.testing.assert_allclose(
        maher_counts(1, counts, rng=seed), expected, rtol=1e-14, atol=0
    )


def test_multinomial_percentages_do_not_wrap_for_large_counts() -> None:
    np.testing.assert_array_equal(
        rmultinom_reveals(1, [1e17, 0], rng=42).ravel(), [100, 0]
    )


def test_public_stochastic_reveals_handles_large_supported_multinomial() -> None:
    _, regional, params, _ = load_love_example()
    regional.iloc[:, 1:] = 0.0
    regional.iloc[0, 1] = 1e17
    result = run_reveals(
        regional,
        params["ppes"],
        RevealsConfig("lake", 300, iterations=2, stochastic=True, seed=42),
    )
    means = result.table.filter(regex=r"\.mean$").to_numpy()[0]
    np.testing.assert_array_equal(means, [100, *([0] * (len(means) - 1))])


@pytest.mark.parametrize("sampler", [multidraw, rmultinom_reveals])
def test_multinomial_samplers_refuse_unsupported_integer_range(sampler: object) -> None:
    rng = np.random.default_rng(12)
    control = np.random.default_rng(12)
    with pytest.raises(ValidationError, match="supported range"):
        sampler([2**63], rng=rng) if sampler is multidraw else sampler(
            pollen=[2**63], rng=rng
        )  # type: ignore[operator]
    assert rng.random() == control.random()


def test_maher_refuses_lost_positive_support_before_rng() -> None:
    rng = np.random.default_rng(12)
    control = np.random.default_rng(12)
    with pytest.raises(ValidationError, match="support is lost"):
        maher_counts(1, [1e-300, 1e200], rng=rng)
    assert rng.random() == control.random()


@pytest.mark.parametrize("sampler", [multidraw, rmultinom_reveals, maher_counts])
def test_samplers_refuse_subnormal_probability_loss_before_rng(sampler: object) -> None:
    rng = np.random.default_rng(12)
    control = np.random.default_rng(12)
    values = [np.nextafter(0.0, 1.0), 2.0]
    with pytest.raises(ValidationError, match="support is lost"):
        if sampler is multidraw:
            sampler(values, rng=rng)
        else:
            sampler(pollen=values, rng=rng)  # type: ignore[operator]
    assert rng.random() == control.random()


def test_reveals_refuses_subnormal_probability_loss_before_rng() -> None:
    rng = np.random.default_rng(12)
    control = np.random.default_rng(12)
    params = pd.DataFrame({"ppe": [1, 1], "ppe.error": [0.1, 0.1]})
    with pytest.raises(ValidationError, match="support is lost"):
        REVEALS([0, np.nextafter(0.0, 1.0), 2.0], 1, params, deposition=[1, 1], rng=rng)
    assert rng.random() == control.random()


def test_sampling_reproducibility_and_dimensions() -> None:
    first = rmultinom_reveals(50, [20, 30, 50], rng=42)
    second = rmultinom_reveals(50, [20, 30, 50], rng=42)
    np.testing.assert_array_equal(first, second)
    np.testing.assert_allclose(first.sum(axis=0), 100)
    assert multidraw([20, 30, 50], rng=1).sum() == 100
    assert np.all(rnorm_reveals(20, np.ones(20), np.ones(20) * 2, rng=7) >= 0)
    with pytest.raises(ValidationError):
        rnorm_reveals(2, [-1, 2], [0, 0])
    assert (
        rMaher(2, [999, 10, 20], rng=1).shape == maher_counts(2, [10, 20], rng=1).shape
    )


def test_full_bundled_record_and_parameter_reordering(tmp_path: Path) -> None:
    dataset = load_dataset("Tiefer_See")
    params = dataset["paramsTS"]
    pollen = dataset["pollenTS"]
    one = REVEALSinR(
        pollen,
        params,
        "lake",
        600,
        n=2,
        stochastic=False,
        verbose=False,
    )
    two = REVEALSinR(
        pollen,
        params.iloc[::-1],
        "lake",
        600,
        n=2,
        stochastic=False,
        verbose=False,
    )
    pd.testing.assert_frame_equal(one, two)
    assert one.shape == (45, 108)
    np.testing.assert_allclose(one.filter(regex=r"\.mean$").sum(axis=1), 100, atol=0.01)
    with pytest.raises(
        ValidationError, match="Numerical functions do not write artifacts"
    ):
        REVEALSinR(
            pollen.head(2),
            params,
            "lake",
            600,
            n=2,
            stochastic=False,
            writeresults=True,
            output_dir=tmp_path,
            verbose=False,
        )
    assert not list(tmp_path.iterdir())


def test_typed_reveals_result_and_artifacts(tmp_path: Path) -> None:
    dataset = load_dataset("Tiefer_See")
    config = RevealsConfig(
        "lake", 600, iterations=3, stochastic=False, retain_samples=True
    )
    result = run_reveals(dataset["pollenTS"].head(2), dataset["paramsTS"], config)
    assert result.samples is not None
    assert result.samples.shape == (2, 3, 21)
    assert result.manifest.algorithm == "REVEALS"
    path = result.write(tmp_path / "reveals")
    assert (path / "reconstruction.csv").is_file()
    assert (path / "deposition_factors.csv").is_file()
    assert (path / "monte_carlo_samples.npz").is_file()
    assert (path / "run_manifest.json").is_file()
    assert (path / "checksums.json").is_file()


def test_named_landclim_regional_profile_keeps_source_fall_speed() -> None:
    pollen = pd.DataFrame({"age": [1500], "Filipendula": [20], "Betula": [80]})
    params = pd.DataFrame(
        {
            "species": ["Filipendula", "Betula"],
            "fallspeed": [0.006, 0.024],
            "ppe": [1.0, 5.0],
            "ppe.error": [0.0, 0.0],
        }
    )
    with pytest.raises(ValidationError, match="between 0.01 and 0.15"):
        run_reveals(
            pollen,
            params,
            RevealsConfig("lake", 100, stochastic=False),
        )
    with pytest.raises(ValidationError, match="requires gpm neutral"):
        RevealsConfig(
            "lake",
            100,
            fall_speed_profile=LANDCLIM_II_GPM_ANALYTICAL_FALL_SPEED_PROFILE,
        )
    config = RevealsConfig(
        "lake",
        100,
        distance_weighting="gpm neutral",
        fall_speed_profile=LANDCLIM_II_GPM_ANALYTICAL_FALL_SPEED_PROFILE,
        stochastic=False,
        iterations=2,
    )
    result = run_reveals(pollen, params, config)
    assert result.manifest.parameters["fall_speed_profile"] == (
        LANDCLIM_II_GPM_ANALYTICAL_FALL_SPEED_PROFILE
    )
    assert result.table.filter(regex=r"\.mean$").sum(axis=1).iloc[0] == pytest.approx(
        100.0, abs=0.01
    )


@pytest.mark.parametrize(
    "kwargs",
    [
        {"basin_type": "ocean", "basin_diameter_m": 100},
        {"basin_type": "lake", "basin_diameter_m": 1},
        {"basin_type": "lake", "basin_diameter_m": 100, "iterations": 0},
        {
            "basin_type": "lake",
            "basin_diameter_m": 100,
            "region_cutoff_m": 40,
        },
        {
            "basin_type": "lake",
            "basin_diameter_m": 100,
            "stochastic": "yes",
        },
    ],
)
def test_reveals_config_validation(kwargs: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        RevealsConfig(**kwargs)  # type: ignore[arg-type]


@pytest.mark.parametrize("field", ["mean", "sds"])
@pytest.mark.parametrize("scalar", [False, True])
@pytest.mark.parametrize("unresolved", [True, False])
def test_normal_ppe_masks_refuse_without_changing_seeded_broadcast_draws(
    field: str, scalar: bool, unresolved: bool
) -> None:
    values = {"mean": np.array([-0.1, 0.2]), "sds": np.array([2.0, 3.0])}
    original = values[field][0] if scalar else values[field]
    values[field] = np.asarray(original)
    expected_rng = np.random.default_rng(7)
    actual_rng = np.random.default_rng(7)
    expected = rnorm_reveals(
        2, mean=values["mean"], sds=values["sds"], rng=expected_rng
    )
    values[field] = np.ma.array(original, mask=unresolved)
    if unresolved:
        before = actual_rng.bit_generator.state
        with pytest.raises(ValidationError, match=field + " contains masked"):
            rnorm_reveals(2, mean=values["mean"], sds=values["sds"], rng=actual_rng)
        assert actual_rng.bit_generator.state == before
    else:
        actual = rnorm_reveals(
            2, mean=values["mean"], sds=values["sds"], rng=actual_rng
        )
        np.testing.assert_array_equal(actual, expected)
        assert actual.tobytes() == expected.tobytes()
        assert actual_rng.bit_generator.state == expected_rng.bit_generator.state


@pytest.mark.parametrize("ownership", ["borrowed", "snapshot"])
def test_public_reveals_refuses_inexact_native_integer_counts(ownership: str) -> None:
    _, regional, params, _ = load_love_example()
    regional[regional.columns[1]] = 2**53 + 1
    with pytest.raises(ValidationError, match="integer count is not exactly"):
        run_reveals(
            regional,
            params["ppes"],
            RevealsConfig("lake", 300, iterations=2, stochastic=False),
            input_ownership=ownership,
        )


def test_reveals_refuses_inexact_native_integer_supplied_draws() -> None:
    params = pd.DataFrame({"ppe": [1, 1], "ppe.error": [0.1, 0.1]})
    with pytest.raises(ValidationError, match="integer count is not exactly"):
        REVEALS(
            [0, 1, 1],
            1,
            params,
            deposition=[1, 1],
            pollen_draws=[[2**53 + 1, 1]],
            stochastic=False,
        )


@pytest.mark.parametrize("sampler", [multidraw, rmultinom_reveals, maher_counts])
def test_regional_samplers_refuse_inexact_integer_before_rng(sampler: object) -> None:
    rng = np.random.default_rng(12)
    control = np.random.default_rng(12)
    with pytest.raises(ValidationError, match="integer count is not exactly"):
        sampler([2**53 + 1, 1], rng=rng) if sampler is multidraw else sampler(  # type: ignore[operator]
            pollen=[2**53 + 1, 1], rng=rng
        )
    assert rng.random() == control.random()


def test_regional_count_snapshot_precedes_numeric_conversion() -> None:
    source: list[object] = []

    class MutatingNumber:
        def __float__(self) -> float:
            source[1] = 2**53 + 1
            return 1.0

    source.extend([MutatingNumber(), 1])
    from bijux_pollenomics_lra.reconstruction.regional_inputs import _pollen_float_array

    np.testing.assert_array_equal(_pollen_float_array(source), [1, 1])
    assert source[1] == 2**53 + 1


def test_reveals_preserves_floating_weighted_counts() -> None:
    from bijux_pollenomics_lra.reconstruction.regional_inputs import _pollen_float_array

    weights = [0.25, 1.5, float(2**53)]
    np.testing.assert_array_equal(_pollen_float_array(weights), weights)


@pytest.mark.parametrize(
    "factory",
    [
        lambda: np.ma.array([2**53 + 1, 1], mask=[False, False]),
        lambda: pd.Index([2**53 + 1, 1]),
        lambda: pd.array([2**53 + 1, 1], dtype="Int64"),
    ],
)
def test_regional_samplers_refuse_inexact_supported_containers(factory: object) -> None:
    values = factory()  # type: ignore[operator]
    with pytest.raises(ValidationError, match="integer count is not exactly"):
        multidraw(values, rng=1)


def test_regional_nested_list_snapshot_accepts_wide_rows() -> None:
    from bijux_pollenomics_lra.reconstruction.regional_inputs import _pollen_float_array

    values = [[1] * 2048, [2] * 2048]
    np.testing.assert_array_equal(_pollen_float_array(values), np.array(values))


def test_regional_unmasked_array_preserves_positive_support() -> None:
    from decimal import Decimal

    values = np.ma.array([Decimal("1e-400"), Decimal("2")], mask=[False, False])
    with pytest.raises(ValidationError):
        multidraw(values, rng=1)


def test_constant_reveals_draws_have_zero_sd_in_result_and_csv(tmp_path: Path) -> None:
    dataset = load_dataset("Tiefer_See")
    config = RevealsConfig(
        "lake", 600, iterations=100, stochastic=False, retain_samples=True
    )
    result = run_reveals(dataset["pollenTS"].head(1), dataset["paramsTS"], config)
    assert result.samples is not None
    np.testing.assert_array_equal(
        result.samples, np.broadcast_to(result.samples[:, :1], result.samples.shape)
    )
    columns = [
        name for name in result.table if isinstance(name, str) and name.endswith(".sd")
    ]
    assert columns
    np.testing.assert_array_equal(result.table[columns].to_numpy(), 0)
    saved = pd.read_csv(
        result.write(tmp_path / "constant-reveals") / "reconstruction.csv"
    )
    np.testing.assert_array_equal(saved[columns].to_numpy(), 0)


def test_parameter_metadata_order_does_not_change_labelled_reconstruction() -> None:
    pollen = pd.DataFrame({"age": [1000], "A": [20], "B": [20]})
    params = pd.DataFrame(
        {
            "note": ["B", "A"],
            "fallspeed": [0.03, 0.03],
            "ppe": [1.0, 4.0],
            "ppe.error": [0.0, 0.0],
        },
        index=pd.Index(["A", "B"], name="taxon"),
    )
    config = RevealsConfig("lake", 100, stochastic=False, iterations=2)
    original = run_reveals(pollen, params, config).table
    reordered = run_reveals(
        pollen, params[["fallspeed", "note", "ppe", "ppe.error"]], config
    ).table
    pd.testing.assert_frame_equal(original, reordered)
    assert original["A.mean"].iloc[0] == pytest.approx(80.0)
    assert original["B.mean"].iloc[0] == pytest.approx(20.0)


def test_parameter_index_name_is_required_for_public_reconstruction() -> None:
    pollen = pd.DataFrame({"age": [1000], "A": [20], "B": [20]})
    params = pd.DataFrame(
        {"fallspeed": [0.03, 0.03], "ppe": [1.0, 4.0], "ppe.error": [0.0, 0.0]},
        index=pd.Index(["A", "B"]),
    )
    config = RevealsConfig("lake", 100, stochastic=False, iterations=2)
    with pytest.raises(ValidationError, match="taxon identity is ambiguous"):
        run_reveals(pollen, params, config)
    result = run_reveals(pollen, params.rename_axis("taxon"), config).table
    assert result["A.mean"].iloc[0] == pytest.approx(80.0)
    assert result["B.mean"].iloc[0] == pytest.approx(20.0)
