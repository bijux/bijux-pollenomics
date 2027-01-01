"""Test exact synthetic survival-ratio controls."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.chronology.mixing.fraction_survival import (
    compatible_rates,
    survival_ratio,
)


def test_fixed_residence_times_identify_candidates() -> None:
    first, second = {1: F(1)}, {2: F(1)}
    assert survival_ratio(first, second, F(1, 2)) == 2
    assert compatible_rates(first, second, (F(1), F(1, 2), F(1, 3)), F(2), F(0)) == (
        F(1, 2),
    )
    assert compatible_rates(first, second, (F(1), F(1, 2)), F(3, 2), F(1, 2)) == (
        F(1),
        F(1, 2),
    )


def test_distinct_distributions_can_share_a_ratio_at_distinct_rates() -> None:
    first, second = {2: F(1)}, {1: F(1, 3), 3: F(2, 3)}
    assert survival_ratio(first, second, F(1)) == 1
    assert survival_ratio(first, second, F(1, 2)) == 1
    assert survival_ratio(first, second, F(3, 4)) != 1


@pytest.mark.parametrize("q", [F(0), F(-1), F(2)])
def test_zero_or_invalid_survival_is_rejected(q: F) -> None:
    with pytest.raises(ValueError):
        survival_ratio({1: F(1)}, {2: F(1)}, q)


@pytest.mark.parametrize("law", [{}, {0: F(1)}, {1: F(-1), 2: F(2)}, {1: F(1, 2)}])
def test_invalid_residence_distributions_are_rejected(law: dict[int, F]) -> None:
    with pytest.raises(ValueError):
        survival_ratio(law, {2: F(1)}, F(1))
