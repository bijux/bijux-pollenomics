"""Check finite-universe simultaneous unseen-taxa coverage by enumeration."""

from fractions import Fraction as F
from math import comb

import pytest

from bijux_pollenomics.analysis.lra.observation.richness import unseen_upper_bound


def test_exact_coverage_across_all_present_taxon_counts() -> None:
    universe, replicates, d, alpha = 4, 4, F(1, 2), F(1, 10)
    q = (1 - d) ** replicates
    for present in range(universe + 1):
        failure = sum(
            (
                F(comb(present, seen)) * (1 - q) ** seen * q ** (present - seen)
                for seen in range(present + 1)
                if present - seen
                > unseen_upper_bound(universe, seen, replicates, d, alpha)
            ),
            F(),
        )
        assert failure <= alpha


def test_zero_detected_perfect_detection_and_vanishing_bound() -> None:
    assert unseen_upper_bound(5, 0, 2, F(1), F(1, 20)) == 0
    assert unseen_upper_bound(5, 0, 2, F(0), F(1, 20)) == 5
    assert unseen_upper_bound(5, 0, 2, F(1, 100000), F(1, 20)) == 5
    with pytest.raises(ValueError):
        unseen_upper_bound(5, 0, 0, F(1), F(1, 20))


def test_shared_failure_can_break_independent_coverage() -> None:
    # A shared failure flag misses all four taxa in every replicate with
    # probability 1/2, despite per-replicate marginal detection probability 1/2.
    bound = unseen_upper_bound(4, 0, 8, F(1, 2), F(1, 10))
    assert bound == 0
    shared_failure_probability = F(1, 2)
    assert shared_failure_probability > F(1, 10)
