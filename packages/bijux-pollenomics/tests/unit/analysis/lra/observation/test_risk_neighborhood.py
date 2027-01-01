"""Verify finite count-law uncertainty and bounded fixed-rule risks."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.observation.risk_neighborhood import (
    finite_neighborhood_risk,
    fixed_rule_risk,
    total_variation,
)


def test_count_law_neighborhood_has_exact_witness_and_bound() -> None:
    # Binomial n=2, p=1/2; rule rejects at count two under the null state.
    fitted = (F(1, 4), F(1, 2), F(1, 4))
    inside = (F(3, 8), F(1, 4), F(3, 8))
    outside = (F(1, 2), F(0), F(1, 2))
    loss = (F(0), F(0), F(1))
    assert total_variation(fitted, inside) == F(1, 4)
    assert total_variation(fitted, outside) == F(1, 2)
    assert fixed_rule_risk(fitted, loss) == F(1, 4)
    risk, indices = finite_neighborhood_risk(
        fitted, (fitted, inside, outside), loss, F(1, 4)
    )
    assert (risk, indices) == (F(3, 8), (1,))
    assert risk <= fixed_rule_risk(fitted, loss) + F(1, 4)


def test_bad_or_empty_neighborhood_is_refused() -> None:
    fitted = (F(1, 2), F(1, 2))
    with pytest.raises(ValueError, match="No supplied alternative"):
        finite_neighborhood_risk(fitted, ((F(1), F(0)),), (F(0), F(1)), F(0))
    with pytest.raises(ValueError):
        finite_neighborhood_risk(fitted, (fitted,), (F(0), F(1)), F(-1))
