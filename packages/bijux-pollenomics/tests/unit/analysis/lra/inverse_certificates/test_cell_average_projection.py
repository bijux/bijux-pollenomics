"""Exact cell-average forward error under a declared smooth synthetic source."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.inverse_certificates.cell_average_projection import (
    h1_forward_bound,
    linear_source_integral,
)


def test_exact_projected_integral_and_h1_bound() -> None:
    for n in range(1, 15):
        value, error = linear_source_integral(n)
        assert error == F(1, 12 * n * n)
        assert value + error == F(1, 3)
        assert error <= h1_forward_bound(n, F(1), F(1))
    assert linear_source_integral(1) == (F(1, 4), F(1, 12))


def test_invalid_or_missing_bound_is_refused() -> None:
    with pytest.raises(ValueError):
        linear_source_integral(0)
    with pytest.raises(ValueError):
        h1_forward_bound(2, F(-1), F(1))
    with pytest.raises(ValueError):
        h1_forward_bound(2, F(1), None)  # type: ignore[arg-type]
