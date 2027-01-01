"""Exact size controls for a searched alternative-specific nuisance."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.uncertainty.nuisance_search import (
    rejection_probability,
    searched_statistic,
    supremum_tail_probabilities,
)


def test_search_changes_null_law_and_supremum_controls_size() -> None:
    space = ("00", "01", "10", "11")
    x = {s: F(int(s[0])) for s in space}
    y = {s: F(int(s[1])) for s in space}
    searched = searched_statistic(space, (x, y))
    fair = dict.fromkeys(space, F(1, 4))
    rare = {"00": F(9, 16), "01": F(3, 16), "10": F(3, 16), "11": F(1, 16)}
    assert sum(fair[s] for s in space if searched[s] == 1) == F(3, 4)
    assert sum(fair[s] for s in space if x[s] == 1) == F(1, 2)
    fixed_p = supremum_tail_probabilities(x, (fair, rare))
    assert rejection_probability(fixed_p, fair, F(1, 2)) == F(1, 2)
    p = supremum_tail_probabilities(searched, (fair, rare))
    assert p == {"00": F(1), "01": F(3, 4), "10": F(3, 4), "11": F(3, 4)}
    for alpha in (F(0), F(1, 2), F(3, 4), F(1)):
        assert rejection_probability(p, fair, alpha) <= alpha
        assert rejection_probability(p, rare, alpha) <= alpha


def test_ties_zero_mass_and_invalid_distributions() -> None:
    stats = {"a": F(1), "b": F(1), "c": F(0)}
    assert supremum_tail_probabilities(
        stats, ({"a": F(1), "b": F(0), "c": F(0)},)
    ) == dict.fromkeys(stats, F(1))
    with pytest.raises(ValueError):
        supremum_tail_probabilities(stats, ({"a": F(1), "b": F(0)},))
    with pytest.raises(ValueError):
        searched_statistic(("a", "a"), ({"a": F(1)},))
