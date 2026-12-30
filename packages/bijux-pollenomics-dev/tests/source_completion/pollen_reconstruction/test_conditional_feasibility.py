"""Exercise the declared Bökesjön count boundary and exact simplex gap."""

from fractions import Fraction as F
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_conditional_love.feasibility import (
    count_bounds,
    replay,
    represented_gap,
)

ROOT = Path(__file__).resolve().parents[5]


def test_reproduces_bokesjon_density_ranges_and_half_background_fit() -> None:
    source = replay(ROOT)
    assert source["counts"] == [623, 84]
    assert source["ranges"] == {F(1, 2): (49, 661), F(1): (73, 622), F(2): (97, 560)}
    lo, hi = source["ranges"][F(1)]
    assert lo <= 622 <= hi < 623
    assert source["fit_converged"]
    assert 0 <= source["represented_diagnostic"] < F(source["tolerance"])
    assert 0 <= source["normalized_problem_gap"] < F(source["tolerance"])
    if source["reported_gap"] == 0:
        assert source["represented_diagnostic"] > 0


def test_exact_gap_refuses_nonclosing_witness_and_detects_changed_candidate() -> None:
    vertices = ((F(3, 4), F(1, 4)), (F(1, 4), F(3, 4)))
    observed = (F(1, 2), F(1, 2))
    assert represented_gap(vertices, observed, observed, require_simplex=True) == 0
    assert represented_gap(vertices, (F(1), F(0)), observed, require_simplex=True) > 0
    with pytest.raises(ValueError, match="simplex"):
        represented_gap(vertices, (F(1), F(1, 100)), observed, require_simplex=True)
    with pytest.raises(ValueError, match="positive predictions"):
        represented_gap(
            ((F(1), F(1)), (F(0), F(0))), observed, observed, require_simplex=True
        )
    with pytest.raises(ValueError, match="positive effort"):
        count_bounds(0, observed, observed, F(1))
