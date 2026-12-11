"""Check conditional LOVE signs and retained English refusal summaries."""

from fractions import Fraction

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.reconstruction.analytical import lov


def _exact(
    counts: list[int], corrections: list[int]
) -> tuple[list[Fraction], list[bool]]:
    total = sum(counts)
    if total <= 0:
        raise ValueError("Positive total required")
    background = sum(corrections)
    if any(value < 0 for value in counts + corrections):
        raise ValueError("Nonnegative inputs required")
    values = [
        Fraction(c, total) * (1 + background) - r
        for c, r in zip(counts, corrections, strict=True)
    ]
    admitted = [
        c * (1 + background) >= total * r
        for c, r in zip(counts, corrections, strict=True)
    ]
    return values, admitted


@pytest.mark.parametrize(
    "counts,corrections",
    [([1, 1], [0, 0]), ([1, 1], [1, 0]), ([0, 2], [1, 0]), ([1, 9], [10, 0])],
)
def test_exact_sign_condition_matches_actual_analytical_consumer(
    counts: list[int], corrections: list[int]
) -> None:
    expected, admitted = _exact(counts, corrections)
    pollen = pd.DataFrame({"coordinate": [0], "A": [counts[0]], "B": [counts[1]]})
    ppe = pd.DataFrame(
        {
            "Taxon": ["A", "B"],
            "ppe": [1.0, 1.0],
            "ppe.error": [0.0, 0.0],
            "fallspeed": [0.02, 0.02],
        }
    )
    result = lov(pollen, corrections, {"ppes": ppe, "error": False}, stochastic=False)
    np.testing.assert_allclose(
        result, [float(value) for value in expected], atol=1e-14, rtol=0
    )
    assert [value >= 0 for value in expected] == admitted
    assert sum(expected) == 1


def test_condition_rejects_invalid_inputs() -> None:
    for counts, corrections in (([0, 0], [0, 0]), ([1, -1], [0, 0]), ([1, 1], [0, -1])):
        with pytest.raises(ValueError):
            _exact(counts, corrections)


def test_actual_consumer_refuses_zero_total_and_nonpositive_ppe() -> None:
    pollen = pd.DataFrame({"coordinate": [0], "A": [0], "B": [0]})
    ppe = pd.DataFrame(
        {
            "Taxon": ["A", "B"],
            "ppe": [1.0, 1.0],
            "ppe.error": [0.0, 0.0],
            "fallspeed": [0.02, 0.02],
        }
    )
    with pytest.raises(ValueError):
        lov(pollen, [0, 0], {"ppes": ppe, "error": False}, stochastic=False)
    pollen.loc[0, "A"] = 1
    ppe.loc[0, "ppe"] = 0
    with pytest.raises(ValueError):
        lov(pollen, [0, 0], {"ppes": ppe, "error": False}, stochastic=False)
