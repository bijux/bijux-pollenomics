"""Independent arithmetic controls with injected, synthetic ring kernels."""

from fractions import Fraction

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction import analytical


@pytest.fixture
def ring_case(monkeypatch):
    taxa = ["A", "B", "C"]
    speeds = [0.02, 0.03, 0.04]
    pollen = pd.DataFrame([[1, 1, 1, 1]], columns=["age", *taxa])
    ppe = pd.DataFrame(
        {"Taxon": taxa, "fallspeed": speeds, "ppe": [1, 1, 1], "ppe.error": [0, 0, 0]}
    )
    params = {
        "ppes": ppe,
        "fallspeed": ppe[["Taxon", "fallspeed"]],
        "dBasinLocal": 10,
        "dwm": "lsm unstable",
        "error": False,
    }
    radii = pd.DataFrame({"inner": [6, 10], "outer": [10, 20], "mean": [8, 15]})
    regional = {10: [3, 1, 1], 20: [1, 2, 3]}
    local = {10: [1, 1, 1], 20: [2, 1, 1]}

    def kernel(speed, _kind, diameter, _method, extent):
        index = speeds.index(speed)
        return (regional[diameter] if extent == 100_000 else local[extent])[index]

    monkeypatch.setattr(analytical, "DispersalFactorK", kernel)
    draws = np.array([[0.5, 1 / 3, 1 / 6]])
    return pollen, params, radii, draws


def reference(regional, regional_kernel, local_kernel):
    denominator = sum(x * k for x, k in zip(regional, local_kernel, strict=True))
    correction = [
        x * k / denominator for x, k in zip(regional, regional_kernel, strict=True)
    ]
    return [Fraction(1, 3) * (1 + sum(correction)) - x for x in correction]


def test_two_ring_raw_love_matches_independent_rational_arithmetic(ring_case):
    pollen, params, radii, regional_draws = ring_case
    result = analytical.LOVEr(
        pollen,
        pollen,
        params,
        radii,
        2,
        repeats=1,
        stochastic=False,
        regional_cover_draws=regional_draws,
        local_ppe_draws=np.ones((1, 2, 3)),
        local_count_draws=np.ones((1, 2, 3)),
        return_samples=True,
    )
    fractions = [Fraction(1, 2), Fraction(1, 3), Fraction(1, 6)]
    expected = [
        reference(fractions, [3, 1, 1], [1, 1, 1]),
        reference(fractions, [1, 2, 3], [2, 1, 1]),
    ]
    assert expected == [
        [Fraction(-1, 2), Fraction(2, 3), Fraction(5, 6)],
        [Fraction(10, 27), Fraction(7, 27), Fraction(10, 27)],
    ]
    np.testing.assert_allclose(
        result["samples"][0], np.array(expected, dtype=float), rtol=1e-15, atol=1e-15
    )
    assert result["samples"][0, 0, 0] < 0


def test_ring_arithmetic_refuses_overlapping_rings_and_misaligned_taxa(ring_case):
    pollen, params, radii, regional_draws = ring_case
    overlapping = radii.copy()
    overlapping.loc[1, "inner"] = 9
    with pytest.raises(ValidationError, match="Rings must not overlap"):
        analytical.LOVEr(
            pollen,
            pollen,
            params,
            overlapping,
            2,
            repeats=1,
            stochastic=False,
            regional_cover_draws=regional_draws,
        )
    with pytest.raises(ValidationError, match="taxa must agree exactly"):
        analytical.LOVEr(
            pollen,
            pollen[["age", "B", "A", "C"]],
            params,
            radii,
            2,
            repeats=1,
            stochastic=False,
            regional_cover_draws=regional_draws,
        )


def test_aligned_taxon_permutation_preserves_signed_outputs(ring_case):
    pollen, params, radii, regional_draws = ring_case
    arguments = {
        "repeats": 1,
        "stochastic": False,
        "local_ppe_draws": np.ones((1, 2, 3)),
        "local_count_draws": np.ones((1, 2, 3)),
        "return_samples": True,
    }
    original = analytical.LOVEr(
        pollen,
        pollen,
        params,
        radii,
        2,
        regional_cover_draws=regional_draws,
        **arguments,
    )["samples"]
    order = [2, 0, 1]
    reordered = pollen[["age", "C", "A", "B"]]
    permuted = analytical.LOVEr(
        reordered,
        reordered,
        params,
        radii,
        2,
        regional_cover_draws=regional_draws[:, order],
        **arguments,
    )["samples"]
    np.testing.assert_allclose(permuted, original[:, :, order], rtol=1e-15, atol=1e-15)


def test_zero_local_kernel_refuses_undefined_correction(ring_case, monkeypatch):
    pollen, params, radii, regional_draws = ring_case
    monkeypatch.setattr(analytical, "DispersalFactorK", lambda *_args: 0)
    with pytest.raises(
        ValidationError, match="correction denominator is zero or undefined"
    ):
        analytical.LOVEr(
            pollen,
            pollen,
            params,
            radii,
            2,
            repeats=1,
            stochastic=False,
            regional_cover_draws=regional_draws,
        )


def test_unequal_ppe_and_counts_use_correct_relative_weights(ring_case):
    pollen, params, radii, regional_draws = ring_case
    pollen = pollen.copy()
    pollen.loc[0, ["A", "B", "C"]] = [2, 3, 4]
    ppe = params["ppes"].copy()
    ppe.loc[:, "ppe"] = [1, 3, 2]
    params = {**params, "ppes": ppe}
    result = analytical.LOVEr(
        pollen,
        pollen,
        params,
        radii,
        2,
        repeats=1,
        stochastic=False,
        regional_cover_draws=regional_draws,
        local_ppe_draws=np.array([[[1, 3, 2], [1, 3, 2]]]),
        local_count_draws=np.array([[[2, 3, 4], [2, 3, 4]]]),
        return_samples=True,
    )
    regional = [Fraction(1, 2), Fraction(1, 3), Fraction(1, 6)]
    weighted = [Fraction(2, 5), Fraction(1, 5), Fraction(2, 5)]
    expected = []
    for regional_kernel, local_kernel in (
        ([3, 1, 1], [1, 1, 1]),
        ([1, 2, 3], [2, 1, 1]),
    ):
        denominator = sum(x * k for x, k in zip(regional, local_kernel, strict=True))
        correction = [
            x * k / denominator for x, k in zip(regional, regional_kernel, strict=True)
        ]
        expected.append(
            [
                w * (1 + sum(correction)) - c
                for w, c in zip(weighted, correction, strict=True)
            ]
        )
    np.testing.assert_allclose(
        result["samples"][0], np.array(expected, dtype=float), rtol=1e-15, atol=1e-15
    )
