"""Exact conditional branch and fold-refusal controls."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.chronology.mixture_moments import Interval
from bijux_pollenomics.analysis.ecology.equilibrium_branch import (
    AffineEquilibrium,
    require_nonzero_jacobian,
)


def test_complete_connected_affine_branch_includes_its_boundaries() -> None:
    model = AffineEquilibrium(
        Interval(F(0), F(2)), Interval(F(0), F(2)), Interval(F(1), F(2))
    )
    assert model.root_enclosure == Interval(F(0), F(2))
    for forcing in (F(0), F(1), F(2)):
        for slope in (F(1), F(2)):
            root = model.root(forcing, slope)
            assert slope * root - forcing == 0
            assert model.state_domain.lower <= root <= model.state_domain.upper


def test_fold_unverified_and_missing_branch_are_refused() -> None:
    # g=x²-u has Jacobian 2x and a fold at (x,u)=(0,0).
    with pytest.raises(ValueError, match="nonzero Jacobian"):
        require_nonzero_jacobian(Interval(F(-2), F(2)), verified=True)
    with pytest.raises(ValueError, match="nonzero Jacobian"):
        require_nonzero_jacobian(Interval(F(1), F(2)), verified=False)
    with pytest.raises(ValueError, match="nonzero Jacobian"):
        require_nonzero_jacobian(None, verified=True)
    with pytest.raises(ValueError, match="not contained"):
        AffineEquilibrium(
            Interval(F(0), F(1)), Interval(F(0), F(2)), Interval(F(1), F(2))
        )
