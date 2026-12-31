"""Check stationary populations and native clock declarations separately."""

from dataclasses import replace
from fractions import Fraction as Q
import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.pollen_age_support.abborrtjarnen_bacon.sampling_clock import (
    project_written_state,
    replay_retained_clock,
    retained_clock_protocols,
    stationary_clocks,
    verify_stationary_clock,
)

ROOT = Path(__file__).resolve().parents[6]


def test_three_state_metropolis_clock_and_projection() -> None:
    fixed = (Q(1, 2), Q(1, 3), Q(1, 6))
    accepted = tuple(
        tuple(
            Q() if i == j else Q(1, 2) * min(Q(1), right / left)
            for j, right in enumerate(fixed)
        )
        for i, left in enumerate(fixed)
    )
    result = stationary_clocks(fixed, accepted)
    assert result.exit_rates == (Q(1, 2), Q(3, 4), Q(1))
    assert result.accepted_event == (Q(3, 8), Q(3, 8), Q(1, 4))
    assert sum(
        abs(x - y) for x, y in zip(fixed, result.accepted_event, strict=True)
    ) / 2 == Q(1, 8)
    assert (
        tuple(
            sum(p * v for p, v in zip(result.accepted_event, column, strict=True))
            for column in zip(*result.accepted_transition, strict=True)
        )
        == result.accepted_event
    )
    assert project_written_state(fixed, ("A", "A", "B")) == {"A": Q(5, 6), "B": Q(1, 6)}
    assert project_written_state(result.accepted_event, ("A", "A", "B")) == {
        "A": Q(3, 4),
        "B": Q(1, 4),
    }


def test_accepted_self_events_and_zero_rate_states() -> None:
    fixed = (Q(1, 2), Q(1, 3), Q(1, 6))
    result = stationary_clocks(
        fixed, ((Q(1), Q(), Q()), (Q(), Q(1, 2), Q()), (Q(), Q(), Q()))
    )
    assert result.accepted_event == (Q(3, 4), Q(1, 4), Q())
    with pytest.raises(ValueError, match="stationary"):
        stationary_clocks((Q(1, 2), Q(1, 2)), ((Q(), Q(1)), (Q(), Q())))
    with pytest.raises(ValueError, match="no accepted events"):
        stationary_clocks((Q(1),), ((Q(),),))


def test_retained_clock_declarations() -> None:
    protocols = retained_clock_protocols(ROOT)
    assert protocols["legacy"] == "accepted_joint_transition"
    assert protocols["current"] == "fixed_proposal_transition"
    assert protocols["legacy_dwell_correction"] == "unavailable"


def test_compiled_clock_on_retained_bacon_account() -> None:
    configured = os.environ.get("BIJUX_LRA_BACON_EVENT_CLOCK_CHECKER")
    if not configured:
        pytest.skip("compiled Bacon accepted-event checker not selected")
    checker = Path(configured)
    result = replay_retained_clock(ROOT, checker)
    assert result.protocols["legacy_dwell_correction"] == "unavailable"
    assert result.control.accepted_event == (Q(3, 8), Q(3, 8), Q(1, 4))
    fixed = (Q(1, 2), Q(1, 3), Q(1, 6))
    accepted = ((Q(1), Q(), Q()), (Q(), Q(1, 2), Q()), (Q(), Q(), Q()))
    with_padding = stationary_clocks(fixed, accepted)
    verify_stationary_clock(with_padding, accepted, checker)
    changed = replace(with_padding, accepted_event=(Q(1, 2), Q(1, 2), Q()))
    with pytest.raises(ValueError, match="checker refused"):
        verify_stationary_clock(changed, accepted, checker)
