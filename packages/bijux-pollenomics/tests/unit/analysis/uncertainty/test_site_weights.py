from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.uncertainty.site_weights import Site, decompose


def test_all_sites_rise_but_changed_weights_reverse_summary():
    sites = (
        Site("a", Q(1, 10), Q(1, 5), Q(1, 10), Q(9, 10)),
        Site("b", Q(4, 5), Q(9, 10), Q(9, 10), Q(1, 10)),
    )
    old, new, values, weights = decompose(sites)
    assert (old, new, values, weights) == (Q(73, 100), Q(27, 100), Q(1, 10), -Q(14, 25))
    assert new - old == values + weights


def test_fixed_weights_unchanged_values_and_missing_support():
    assert decompose((Site("a", Q(1, 4), Q(1, 2), Q(1), Q(1)),))[3] == 0
    assert decompose((Site("a", Q(1, 4), Q(1, 4), Q(1), Q(1)),))[2] == 0
    with pytest.raises(ValueError):
        decompose((Site("a", Q(1, 4), None, Q(1), Q(1)),))  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        decompose((Site("a", Q(0), Q(0), Q(1, 2), Q(1)),))
