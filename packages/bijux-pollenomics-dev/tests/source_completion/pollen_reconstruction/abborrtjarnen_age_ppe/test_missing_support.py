"""Check exact finite completion extrema and the retained scalar study summaries."""

from fractions import Fraction as F
from itertools import product
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.abborrtjarnen_age_ppe.missing_support import (
    complete_variance,
    replay,
)

ROOT = Path(__file__).resolve().parents[6]


def _variance(values: tuple[F, ...]) -> F:
    mean = sum(values, F()) / len(values)
    return sum(((v - mean) ** 2 for v in values), F()) / len(values)


def test_finite_completion_attains_both_endpoints() -> None:
    kept = (F(1, 5), F(4, 5))
    mean, variance = F(1, 2), _variance(kept)
    result = complete_variance(mean, variance, 2, 5)
    candidates = [
        _variance(kept + values) for values in product((F(0), F(1)), repeat=3)
    ]
    assert result.upper == max(candidates)
    assert result.lower == _variance(kept + (result.minimizing_missing_value,) * 3)
    assert result.upper < F(1, 4)
    assert complete_variance(mean, variance, 2, 2).upper == variance
    with pytest.raises(ValueError, match="retained"):
        complete_variance(mean, variance, 0, 2)


def test_retained_abborrtjarnen_scalar_completions() -> None:
    source = replay(ROOT)
    assert (source["requested"], source["retained"]) == (32000, 29332)
    bounds = source["betula_window_3_variance"]
    assert bounds.maximizing_ones == 2668
    assert F("0.00039208") < bounds.lower < F("0.00039209")
    assert F("0.03790125") < bounds.upper < F("0.03790126")
    robust = [
        key for key, (lo, hi) in source["contrast_bounds"].items() if lo > 0 or hi < 0
    ]
    assert robust == [("3", "9", "Betula")]
    assert F("0.01694646") < source["contrast_bounds"][robust[0]][0] < F("0.01694647")
    assert source["contrast_bounds"][("3", "4", "Betula")][0] < 0
