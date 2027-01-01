"""Exact enumeration of a synthetic target-or-cap count protocol."""

from fractions import Fraction as F
from itertools import product

import pytest

from bijux_pollenomics.analysis.lra.inputs.stopped_counts import (
    stopped_count_probability,
    stopped_path_probability,
)


def test_paths_and_stopped_statistics_have_exact_mass_one() -> None:
    p, target, cap = F(1, 2), 2, 3
    stopped = [
        (True, True),
        (True, False, True),
        (False, True, True),
        (True, False, False),
        (False, True, False),
        (False, False, True),
        (False, False, False),
    ]
    assert (
        sum(
            (
                stopped_path_probability(path, probability=p, target=target, cap=cap)
                for path in stopped
            ),
            F(0),
        )
        == 1
    )
    for successes, failures in ((2, 0), (2, 1), (1, 2), (0, 3)):
        value = stopped_count_probability(
            probability=p,
            target=target,
            cap=cap,
            target_count=successes,
            other_count=failures,
        )
        independent = sum(
            (
                stopped_path_probability(path, probability=p, target=target, cap=cap)
                for path in stopped
                if sum(path) == successes and len(path) - sum(path) == failures
            ),
            F(0),
        )
        assert value.probability == independent
    assert (
        stopped_count_probability(
            probability=p, target=target, cap=cap, target_count=2, other_count=1
        ).cause
        == "target"
    )
    assert (
        stopped_count_probability(
            probability=p, target=target, cap=cap, target_count=1, other_count=2
        ).cause
        == "cap"
    )


def test_likelihood_ratio_and_small_null_calibration_are_specific_to_the_rule() -> None:
    # At k=2, n=3 the stopped and fixed-total combinatorial factors are 2
    # and 3 respectively; both cancel in likelihood ratios between p values.
    stopped_a = stopped_count_probability(
        probability=F(1, 3), target=2, cap=3, target_count=2, other_count=1
    ).probability
    stopped_b = stopped_count_probability(
        probability=F(2, 3), target=2, cap=3, target_count=2, other_count=1
    ).probability
    fixed_a, fixed_b = 3 * F(1, 3) ** 2 * F(2, 3), 3 * F(2, 3) ** 2 * F(1, 3)
    assert stopped_a / stopped_b == fixed_a / fixed_b
    # For p=1/2, the fixed-n inclusive upper-tail rule at alpha 1/2 rejects
    # target-reaching paths of lengths two or three. Their total mass is 1/2.
    paths = ((True, True), (True, False, True), (False, True, True))
    assert sum(
        (
            stopped_path_probability(path, probability=F(1, 2), target=2, cap=3)
            for path in paths
        ),
        F(0),
    ) == F(1, 2)
    # Independently fixed n=2 has four equally likely paths.
    assert (
        sum((F(1, 2) ** len(path) for path in product((False, True), repeat=2)), F(0))
        == 1
    )


def test_missing_stop_metadata_and_impossible_paths_refuse() -> None:
    with pytest.raises(ValueError, match="target and total cap"):
        stopped_count_probability(
            probability=F(1, 2), target=2, cap=None, target_count=1, other_count=1
        )  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="continue after"):
        stopped_path_probability(
            (True, True, False), probability=F(1, 2), target=2, cap=3
        )
    with pytest.raises(ValueError, match="ends before"):
        stopped_path_probability((False,), probability=F(1, 2), target=2, cap=3)
    with pytest.raises(ValueError, match="incompatible"):
        stopped_count_probability(
            probability=F(1, 2), target=2, cap=3, target_count=1, other_count=0
        )


def test_target_above_cap_reduces_to_the_fixed_binomial_distribution() -> None:
    fixed_distribution = {
        count: stopped_count_probability(
            probability=F(1, 2),
            target=3,
            cap=2,
            target_count=count,
            other_count=2 - count,
        ).probability
        for count in range(3)
    }
    assert fixed_distribution == {0: F(1, 4), 1: F(1, 2), 2: F(1, 4)}
