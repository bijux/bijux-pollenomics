"""Exact paired-covariance ranking controls on synthetic residuals."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.uncertainty.residual_covariance_order import (
    DiagonalCovariance,
    ResidualModel,
    compare_residual_losses,
    loss_difference_extrema,
)

AXES = ("taxon-a", "taxon-b")


def test_same_covariance_state_witnesses_reversal_tie_and_exact_extrema() -> None:
    left = ResidualModel("a", (F(1), F(0)), AXES)
    right = ResidualModel("b", (F(0), F(1)), AXES)
    family = (
        DiagonalCovariance("favor-right", (F(1), F(4)), AXES),
        DiagonalCovariance("favor-left", (F(4), F(1)), AXES),
        DiagonalCovariance("tie", (F(1), F(1)), AXES),
    )
    rows = compare_residual_losses(left, right, family)
    assert [(row.covariance_id, row.difference) for row in rows] == [
        ("favor-right", F(3, 4)),
        ("favor-left", F(-3, 4)),
        ("tie", F(0)),
    ]
    low, high = loss_difference_extrema(rows)
    assert (low.covariance_id, high.covariance_id) == ("favor-left", "favor-right")
    assert low.left_loss == F(1, 4) and low.right_loss == 1
    assert high.left_loss == 1 and high.right_loss == F(1, 4)


def test_uniform_order_and_invalid_covariance_controls() -> None:
    left = ResidualModel("small", (F(1), F(0)), AXES)
    right = ResidualModel("large", (F(2), F(0)), AXES)
    family = (
        DiagonalCovariance("one", (F(1), F(1)), AXES),
        DiagonalCovariance("four", (F(4), F(1)), AXES),
    )
    assert all(
        row.difference < 0 for row in compare_residual_losses(left, right, family)
    )
    with pytest.raises(ValueError, match="positive"):
        DiagonalCovariance("singular", (F(0), F(1)), AXES)
    with pytest.raises(ValueError, match="nonempty"):
        compare_residual_losses(left, right, ())
    with pytest.raises(ValueError, match="unique"):
        compare_residual_losses(left, right, (family[0], family[0]))
    with pytest.raises(ValueError, match="distinct"):
        compare_residual_losses(left, left, family)


def test_mismatched_taxon_axes_are_refused() -> None:
    left = ResidualModel("left", (F(1), F(0)), AXES)
    right = ResidualModel("right", (F(0), F(1)), tuple(reversed(AXES)))
    covariance = DiagonalCovariance("valid", (F(1), F(1)), AXES)
    with pytest.raises(ValueError, match="axes must match"):
        compare_residual_losses(left, right, (covariance,))
