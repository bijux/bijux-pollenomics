"""Compare every finite placement under the same focusing scenarios."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.spatial_certificates.core_design import (
    CoreCandidate,
    minimax_cores,
)
from bijux_pollenomics.analysis.lra.spatial_certificates.tile_error import (
    simplification_error_bound,
    weighted_mean,
)


def test_uniform_weight_and_bounded_weight_sensitivity() -> None:
    deposition = (F(1, 4), F(3, 4))
    assert weighted_mean((F(1), F(1)), deposition) == F(1, 2)
    bound = simplification_error_bound(
        (F(1), F(1)), deposition, (F(1, 2), F(0)), (F(0), F(0))
    )
    assert abs(weighted_mean((F(3, 2), F(1)), deposition) - F(1, 2)) <= bound
    with pytest.raises(ValueError, match="positive lower bound"):
        simplification_error_bound((F(1),), (F(1, 2),), (F(1),), (F(0),))


def test_minimax_core_and_ties_over_complete_scenario_axis() -> None:
    a = CoreCandidate("A", (F(0), F(1, 2)), (F(1, 10), F(1, 10)))
    b = CoreCandidate("B", (F(1, 4), F(1, 4)), (F(1, 10), F(1, 10)))
    assert minimax_cores((a, b)) == (F(13, 80), ("B",))
    assert minimax_cores((b, CoreCandidate("C", b.bias, b.variance))) == (
        F(13, 80),
        ("B", "C"),
    )
    with pytest.raises(ValueError, match="scenario axis"):
        minimax_cores((a, CoreCandidate("bad", (F(0),), (F(0),))))
