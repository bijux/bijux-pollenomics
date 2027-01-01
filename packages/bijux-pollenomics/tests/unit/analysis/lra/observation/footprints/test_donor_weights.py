from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.observation.footprints.donor_weights import (
    Site,
    summaries,
)


def test_site_and_donor_estimands_and_duplicate_invariance() -> None:
    a = Site("A", ("d1",), Q(1))
    b = Site("B", ("d1",), Q(1))
    c = Site("C", ("d2",), Q(-1))
    assert summaries((a, b, c)) == (Q(1, 3), Q(0), 3, 2)
    assert summaries((a, b, c, a)) == (Q(1, 3), Q(0), 3, 2)
    with pytest.raises(ValueError):
        summaries((a, Site("A", ("d1",), Q(0))))


def test_unavailable_or_multiple_donors_are_not_imputed() -> None:
    with pytest.raises(ValueError):
        summaries((Site("A", (), Q(1)),))
    with pytest.raises(ValueError):
        summaries((Site("A", ("d1", "d2"), Q(1)),))
    with pytest.raises(ValueError):
        summaries(())
