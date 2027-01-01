"""Finite total variance and missing refused outcome handling."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.uncertainty.refusal_moments import Draw, decompose


def test_outcome_dependent_refusal_reverses_the_conditional_direction() -> None:
    draws = (
        Draw("accepted", F(1, 2), True, F(1, 4)),
        Draw("refused", F(1, 2), False, F(-3, 4)),
    )
    result = decompose(draws)
    assert result.accepted_mean == F(1, 4) and result.refused_mean == F(-3, 4)
    assert result.total_mean == F(-1, 4)
    assert (
        result.total_variance
        == result.within_variance + result.between_variance
        == F(1, 4)
    )


def test_zero_and_unit_admission_are_well_defined() -> None:
    none = decompose((Draw("a", F(1), False, F(1, 4)),))
    assert none.accepted_mass == 0 and none.accepted_mean is None
    assert none.total_variance == none.within_variance == none.between_variance == 0
    all_admitted = decompose((Draw("a", F(1), True, F(1, 4)),))
    assert all_admitted.accepted_mass == 1 and all_admitted.refused_mean is None
    assert all_admitted.total_variance == 0


def test_missing_refused_outcomes_are_not_invented() -> None:
    draws = (
        Draw("accepted", F(1, 2), True, F(1, 4)),
        Draw("refused", F(1, 2), False, None),
    )
    unresolved = decompose(draws)
    assert unresolved.refused_mean is None and unresolved.total_mean is None
    assert (
        unresolved.total_variance is None
        and unresolved.hypothetical_mean_bounds is None
    )
    bounded = decompose(draws, (F(-1), F(1)))
    assert bounded.hypothetical_mean_bounds == (F(-3, 8), F(5, 8))
    assert bounded.total_variance is None
    with pytest.raises(ValueError):
        decompose(draws, (F(1, 2), F(1)))
    with pytest.raises(ValueError):
        decompose(
            (Draw("same", F(1, 2), True, F(0)), Draw("same", F(1, 2), False, None))
        )


def test_nonzero_within_and_between_variance() -> None:
    draws = (
        Draw("a", F(1, 4), True, F(0)),
        Draw("b", F(1, 4), True, F(2)),
        Draw("c", F(1, 4), False, F(1)),
        Draw("d", F(1, 4), False, F(3)),
    )
    result = decompose(draws)
    assert result.accepted_mean == 1 and result.refused_mean == 2
    assert result.total_mean == F(3, 2)
    assert result.within_variance == 1 and result.between_variance == F(1, 4)
    assert result.total_variance == F(5, 4)
