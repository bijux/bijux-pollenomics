"""Finite familywise controls preserve a shared-donor joint null law."""

from fractions import Fraction as F

from bijux_pollenomics.analysis.uncertainty.nuisance_search import (
    rejection_probability,
    searched_statistic,
    supremum_tail_probabilities,
)


def test_shared_and_independent_nulls_require_distinct_familywise_calibration() -> None:
    outcomes = ("00", "01", "10", "11")
    shared = {"00": F(1, 2), "01": F(0), "10": F(0), "11": F(1, 2)}
    independent = dict.fromkeys(outcomes, F(1, 4))
    first = {s: F(int(s[0])) for s in outcomes}
    second = {s: F(int(s[1])) for s in outcomes}
    maximum = searched_statistic(outcomes, (first, second))
    assert sum(shared[s] for s in outcomes if maximum[s] == 1) == F(1, 2)
    assert sum(independent[s] for s in outcomes if maximum[s] == 1) == F(3, 4)
    shared_p = supremum_tail_probabilities(maximum, (shared,))
    independent_p = supremum_tail_probabilities(maximum, (independent,))
    assert rejection_probability(shared_p, shared, F(1, 2)) == F(1, 2)
    assert rejection_probability(independent_p, independent, F(1, 2)) == 0
    assert shared_p["11"] == F(1, 2)
    assert independent_p["11"] == F(3, 4)
