"""Independent B1 controls for unequal, supplied deposition coefficients."""

from __future__ import annotations

from fractions import Fraction

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction.regional import REVEALS, reveals_cover


def test_nonuniform_coefficients_and_ppe_sensitivity_with_exact_intermediates() -> None:
    """Compare scalar and supplied-draw paths against fixed rational arithmetic."""
    counts = (Fraction(6), Fraction(9), Fraction(10))
    ppe = (Fraction(2), Fraction(3), Fraction(5))
    coefficients = (Fraction(1, 2), Fraction(1, 4), Fraction(1))
    changed_ppe = (Fraction(2), Fraction(6), Fraction(5))
    weights = tuple(
        c / p / d for c, p, d in zip(counts, ppe, coefficients, strict=True)
    )
    changed = tuple(
        c / p / d for c, p, d in zip(counts, changed_ppe, coefficients, strict=True)
    )
    assert weights == (Fraction(6), Fraction(12), Fraction(2))
    assert changed == (Fraction(6), Fraction(6), Fraction(2))
    assert tuple(w / sum(weights) for w in weights) == (
        Fraction(3, 10),
        Fraction(3, 5),
        Fraction(1, 10),
    )
    assert tuple(w / sum(changed) for w in changed) == (
        Fraction(3, 7),
        Fraction(3, 7),
        Fraction(1, 7),
    )
    counts_float = [float(x) for x in counts]
    coeff_float = [float(x) for x in coefficients]
    base = reveals_cover(
        counts_float, [float(x) for x in ppe], coeff_float, round_digits=None
    )
    sensitive = reveals_cover(
        counts_float, [float(x) for x in changed_ppe], coeff_float, round_digits=None
    )
    np.testing.assert_allclose(base, [30.0, 60.0, 10.0], rtol=0, atol=1e-12)
    np.testing.assert_allclose(
        sensitive,
        [float(Fraction(300, 7)), float(Fraction(300, 7)), float(Fraction(100, 7))],
        rtol=0,
        atol=1e-12,
    )
    assert sensitive.sum() == pytest.approx(100.0, abs=1e-12)
    params = pd.DataFrame({"ppe": [float(x) for x in ppe], "ppe.error": [0.0] * 3})
    result = REVEALS(
        [0, *counts_float],
        2,
        params,
        deposition=coeff_float,
        pollen_draws=[counts_float, counts_float],
        ppe_draws=[[float(x) for x in ppe], [float(x) for x in changed_ppe]],
        return_samples=True,
    )
    np.testing.assert_array_equal(
        result["samples"], [[30.0, 60.0, 10.0], [42.857, 42.857, 14.286]]
    )


def test_nonuniform_control_respects_taxon_permutation() -> None:
    """The same permutation of all three axes only reorders cover."""
    counts = np.array([6.0, 9.0, 10.0])
    ppe = np.array([2.0, 3.0, 5.0])
    coefficients = np.array([0.5, 0.25, 1.0])
    permutation = np.array([2, 0, 1])
    observed = reveals_cover(
        counts[permutation],
        ppe[permutation],
        coefficients[permutation],
        round_digits=None,
    )
    np.testing.assert_allclose(observed, [10.0, 30.0, 60.0], rtol=0, atol=1e-12)


@pytest.mark.parametrize(
    "coefficients",
    [
        [0.5, 0.0, 1.0],
        [0.5, -0.25, 1.0],
        [0.5, float("nan"), 1.0],
        [0.5, float("inf"), 1.0],
    ],
)
def test_nonuniform_control_refuses_invalid_coefficients(
    coefficients: list[float],
) -> None:
    """Missing numeric support cannot be normalized into a composition."""
    with pytest.raises(ValidationError):
        reveals_cover([6, 9, 10], [2, 3, 5], coefficients, round_digits=None)
