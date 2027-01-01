from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.uncertainty.preferential_selection import (
    inverse_inclusion_mean,
    target_mean_bounds,
)


def test_missing_site_yields_two_attainable_frame_means() -> None:
    assert target_mean_bounds(("a", "b"), (("a", F(1)),)) == (F(1, 2), F(1))
    assert target_mean_bounds(("a", "b"), ()) == (F(0), F(1))
    assert target_mean_bounds(("a", "b"), (("a", F(1)), ("b", F(0)))) == (
        F(1, 2),
        F(1, 2),
    )


def test_design_expectation_with_preferential_inclusion() -> None:
    frame = ("a", "b")
    rates = (("a", F(3, 4)), ("b", F(1, 4)))
    a = inverse_inclusion_mean(frame, (("a", F(1)),), rates)
    b = inverse_inclusion_mean(frame, (("b", F(0)),), rates)
    assert F(3, 4) * a + F(1, 4) * b == F(1, 2)
    assert F(3, 4) * 1 + F(1, 4) * 0 == F(3, 4)


def test_unknown_or_invalid_units_and_rates_are_refused() -> None:
    with pytest.raises(ValueError):
        target_mean_bounds(("a", "b"), (("a", F(1)), ("a", F(0))))
    with pytest.raises(ValueError):
        target_mean_bounds(("a", "b"), (("c", F(1)),))
    with pytest.raises(ValueError):
        inverse_inclusion_mean(("a", "b"), (("a", F(1)),), (("a", F(1)), ("b", F(0))))
    with pytest.raises(ValueError):
        inverse_inclusion_mean(("a", "b"), (("a", F(1)),), (("a", F(1)),))


def test_iterator_observations_are_refused() -> None:
    with pytest.raises(ValueError):
        target_mean_bounds(("a",), iter((("a", F(1)),)))
    with pytest.raises(ValueError):
        inverse_inclusion_mean(("a",), (("a", F(1)),), iter((("a", F(1)),)))
