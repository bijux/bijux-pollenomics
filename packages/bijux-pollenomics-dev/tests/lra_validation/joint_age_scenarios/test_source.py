"""Run the authenticated historical joint-age consumer against its own sources."""

import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.ci.formal.historical_joint_age import run_test

ROOT = Path(__file__).resolve().parents[5]


def test_finite_checker_boundaries_and_unshared_middle() -> None:
    if not os.environ.get("BIJUX_LRA_JOINT_AGE_SCENARIO_CHECKER"):
        pytest.skip("BIJUX_LRA_JOINT_AGE_SCENARIO_CHECKER is not configured")
    run_test("test_finite_checker_boundaries_and_unshared_middle", ROOT)


def test_coherent_speed_refusals_and_exact_represented_ratio() -> None:
    run_test("test_coherent_speed_refusals_and_exact_represented_ratio", ROOT)


def test_synthetic_source_joint_scenarios_with_compiled_checker() -> None:
    if not os.environ.get("BIJUX_LRA_JOINT_AGE_SCENARIO_CHECKER"):
        pytest.skip("BIJUX_LRA_JOINT_AGE_SCENARIO_CHECKER is not configured")
    run_test("test_synthetic_source_joint_scenarios_with_compiled_checker", ROOT)


def test_source_owner_and_snapshot_are_bound() -> None:
    run_test("test_source_owner_and_snapshot_are_bound", ROOT)


def test_policy_roster_refuses_missing_and_foreign_edges() -> None:
    run_test("test_policy_roster_refuses_missing_and_foreign_edges", ROOT)


def test_checker_changed_during_replay_is_refused() -> None:
    run_test("test_checker_changed_during_replay_is_refused", ROOT)


def test_speed_zero_crossing_without_zero_case_is_unresolved() -> None:
    run_test("test_speed_zero_crossing_without_zero_case_is_unresolved", ROOT)


def test_source_interval_change_is_refused() -> None:
    run_test("test_source_interval_change_is_refused", ROOT)
