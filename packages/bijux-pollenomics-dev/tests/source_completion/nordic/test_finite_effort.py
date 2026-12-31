"""Measure the represented half-count prior separately from empirical counts."""

from fractions import Fraction as Q
import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.nordic.finite_effort import (
    half_count_input,
    replay_finnish_inputs,
)


def test_exact_uniform_half_count_mixture() -> None:
    input_counts = {"A": 2, "B": 1, "C": 0, "D": 0}
    result = half_count_input(input_counts)
    assert (result.taxa, result.effort, result.unreported_zero_cells) == (4, 3, 2)
    assert result.prior_mass == Q(2, 5)
    assert result.total_variation == Q(1, 5)
    assert input_counts["C"] == 0
    doubled = half_count_input({key: 2 * count for key, count in input_counts.items()})
    assert doubled.prior_mass == Q(1, 4)
    assert doubled.total_variation == Q(1, 8)
    assert half_count_input({"A": 3, "B": 3}).total_variation == 0


def test_complete_finnish_fold_when_regenerated() -> None:
    location = os.environ.get("BIJUX_NORDIC_FINITE_EFFORT_WORKDIR")
    if not location:
        pytest.skip(
            "set BIJUX_NORDIC_FINITE_EFFORT_WORKDIR to the regenerated Finnish fold"
        )
    result = replay_finnish_inputs(Path(location))
    assert (len(result.targets), len(result.training)) == (435, 1183)
    assert all(row.taxa == 16 for row in result.training.values())
    assert all(
        row.prior_mass == Q(8, row.effort + 8) for row in result.training.values()
    )
    assert sum(len(groups) for groups in result.targets.values()) == 20824
    rows = result.training.values()
    assert (min(row.effort for row in rows), max(row.effort for row in rows)) == (
        2,
        17785,
    )
    assert (
        min(row.prior_mass for row in rows),
        max(row.prior_mass for row in rows),
    ) == (Q(8, 17793), Q(4, 5))
    assert (
        min(row.total_variation for row in rows),
        max(row.total_variation for row in rows),
    ) == (Q(74759, 210965670), Q(7, 10))
