"""Physical shape checks over represented spline segments and actual receivers."""

from fractions import Fraction as F

import numpy as np
import pytest

from bijux_pollenomics_lra.dispersal.kernels import dispersal_factor, lsm_model
from bijux_pollenomics_lra.dispersal.loess import Loess1D
from bijux_pollenomics_lra.dispersal.spline_support import (
    increasing_segments,
    ordinary_lsm_tail_rises,
)
from bijux_pollenomics_lra.models.errors import ValidationError


def test_domain_cannot_claim_extrapolation_and_preserves_clipped_endpoints() -> None:
    x, y, derivatives = (np.array(row) for row in ([0, 1], [1, 0], [-1, -1]))
    with pytest.raises(ValidationError, match="beyond interpolation vertices"):
        Loess1D(x, y, derivatives, (0, 2))
    clipped = Loess1D(x, y, derivatives, (0.25, 0.75))
    assert clipped.predict(0.25) == 0.75
    assert clipped.predict(0.75) == 0.25
    assert np.isnan(clipped.predict(0.8))
    assert increasing_segments(clipped, from_m=F(1, 4), to_m=F(3, 4)) == ()


def test_declining_knots_can_hide_an_interior_positive_slope() -> None:
    model = Loess1D(np.array([0, 1]), np.array([1, 0]), np.array([-4, -4]), (0, 1))
    (rise,) = increasing_segments(model, from_m=F(0), to_m=F(1))
    assert (rise.radius_m, rise.derivative) == (F(1, 2), F(1, 2))
    assert increasing_segments(model, from_m=F(0), to_m=F(1, 4)) == ()


def test_archived_tail_rises_follow_the_actual_receiver() -> None:
    result = ordinary_lsm_tail_rises()
    assert [i for i, w in result.items() if w] == [11, 12, 13, 14, 15]
    assert all(
        95_000 < x.radius_m < 100_000 and x.derivative > 0
        for witnesses in result.values()
        for x in witnesses
    )
    fall = 0.12
    model = lsm_model(fall)
    change = model.predict(95_000) - model.predict(100_000)
    assert change < 0
    for basin in ("lake", "peatland"):
        old = dispersal_factor(fall, basin, 200, "lsm unstable", 95_000)
        new = dispersal_factor(fall, basin, 200, "lsm unstable", 100_000)
        assert new < old
        assert new - old == pytest.approx(change, abs=2e-15)
