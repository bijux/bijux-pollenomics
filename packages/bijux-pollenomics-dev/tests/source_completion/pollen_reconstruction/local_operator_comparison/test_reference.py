"""Independent algebra and axis controls, without reading comparison outputs."""

from fractions import Fraction

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.local_operator_comparison.contract import (
    validate_axes,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.local_operator_comparison.reference import (
    solve,
)


def test_exact_zero_background_control() -> None:
    """An equal-response symmetric panel closes exactly under zero background."""
    value = solve([1, 1], [1.0, 1.0], [0.0, 0.0], "0")
    assert value["signed"] == [Fraction(1, 2), Fraction(1, 2)]
    assert value["projected"] == [Fraction(1, 2), Fraction(1, 2)]
    assert value["residual"] == [Fraction(0), Fraction(0)]
    assert value["feasible"] is True


def test_wrong_taxon_axis_and_zero_denominator_refuse() -> None:
    """A changed taxon axis or zero support cannot enter either operator."""
    with pytest.raises(ValueError, match="taxon axis"):
        validate_axes(["Poaceae", "Betula"], [1, 1], [1.0, 1.0], [0.0, 0.0])
    with pytest.raises(ValueError, match="denominator"):
        validate_axes(["Betula", "Poaceae"], [0, 0], [1.0, 1.0], [0.0, 0.0])
    with pytest.raises(ValueError, match="support"):
        solve([0, 0], [1.0, 1.0], [0.0, 0.0], "0")
