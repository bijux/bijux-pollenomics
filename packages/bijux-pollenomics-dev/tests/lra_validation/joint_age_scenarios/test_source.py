"""Exercise shared-age certificates against actual synthetic consumers."""

from __future__ import annotations

from fractions import Fraction
import json
import os
from pathlib import Path
import subprocess
from typing import Any

import pytest

from bijux_pollenomics_dev.lra_validation.joint_age_scenarios import (
    inspect_source,
    speed_bounds,
)


def test_finite_checker_boundaries_and_unshared_middle() -> None:
    """Preserve zero, exactly 100, 101, reversed and disjoint middle ages."""
    binary = os.environ.get("BIJUX_LRA_JOINT_AGE_SCENARIO_CHECKER")
    if not binary:
        pytest.skip("BIJUX_LRA_JOINT_AGE_SCENARIO_CHECKER is not configured")
    edges = [
        {"source": 0, "target": 1, "admitted": True},
        {"source": 0, "target": 2, "admitted": True},
        {"source": 0, "target": 3, "admitted": True},
        {"source": 1, "target": 0, "admitted": True},
    ]
    case = {
        "ages": [200, 100, 99, 200],
        "edges": edges,
        "limit": 100,
        "activeCount": 1,
        "noIncomingCount": 3,
    }
    paths = [
        {
            "older": 1250,
            "middle": 1100,
            "younger": 1000,
            "firstAllowed": True,
            "secondAllowed": True,
        },
        {
            "older": 1250,
            "middle": 1150,
            "younger": 1000,
            "firstAllowed": True,
            "secondAllowed": True,
        },
    ]
    request = {
        "cases": [case],
        "pathScenarios": paths,
        "pathLimit": 100,
        "pathPossible": False,
    }

    def accepted(value: dict[str, object]) -> bool:
        result = subprocess.run(
            [str(Path(binary).resolve())],
            input=json.dumps(value),
            text=True,
            capture_output=True,
            check=False,
        )
        return result.returncode == 0 and result.stdout.strip() == "accepted"

    assert accepted(request)
    assert not accepted(request | {"pathPossible": True})
    assert not accepted(request | {"cases": [case | {"activeCount": 2}]})
    assert not accepted(request | {"cases": [case | {"noIncomingCount": 2}]})
    assert not accepted(
        request
        | {"cases": [case | {"edges": [{"source": 0, "target": 9, "admitted": True}]}]}
    )
    exact = [
        {
            "older": 1200,
            "middle": 1100,
            "younger": 1000,
            "firstAllowed": True,
            "secondAllowed": True,
        }
    ]
    assert accepted(request | {"pathScenarios": exact, "pathPossible": True})
    assert not accepted(
        request
        | {"pathScenarios": [exact[0] | {"firstAllowed": False}], "pathPossible": True}
    )


def test_coherent_speed_refusals_and_exact_represented_ratio() -> None:
    """Zero and reversed lags stay unresolved rather than becoming speeds."""
    samples = [(1.5, 100, 90), (2.0, 100, 80)]
    result = speed_bounds(samples, complete=True)
    assert result["status"] == "bounded"
    assert result["minimum_positive_case"] == Fraction(1, 10)
    assert result["maximum_positive_case"] == Fraction(3, 20)
    result = speed_bounds(samples + [(1.0, 50, 50), (1.0, 49, 50)], complete=True)
    assert (result["status"], result["zero_lags"], result["reversed_lags"]) == (
        "unresolved",
        1,
        1,
    )
    assert speed_bounds(samples, complete=False)["status"] == "unresolved"
    with pytest.raises(ValueError, match="represented domain"):
        speed_bounds([(float("nan"), 100, 90)], complete=True)
    with pytest.raises(ValueError, match="represented domain"):
        speed_bounds([(1.0, True, 0)], complete=True)


def test_synthetic_source_joint_scenarios_with_compiled_checker() -> None:
    """Bind every declared shared age and pair decision to the real checker."""
    binary = os.environ.get("BIJUX_LRA_JOINT_AGE_SCENARIO_CHECKER")
    if not binary:
        pytest.skip("BIJUX_LRA_JOINT_AGE_SCENARIO_CHECKER is not configured")
    root = Path(__file__).resolve().parents[5]
    result = inspect_source(root, Path(binary))
    assert result["scenarios"] == 4141
    assert result["pair_decisions"] == 115948
    assert len(result["joint_path"]["event_ids"]) == 3
    assert len(result["joint_path"]["pair_distances_km"]) == 2
    assert result["joint_path"]["build_id"]
    assert result["joint_path"]["event_manifest_digest"]
    assert result["joint_path"]["scenario_id"] == "synthetic-joint"
    assert result["joint_path"]["maximum_distance_km"] == 100
    assert result["joint_path"]["maximum_lag_years"] == 100
    assert result["active_50"] == (4, 8)
    assert result["active_100"] == (9, 14)
    assert result["no_incoming_50"] == (4, 5)
    assert result["pairwise_grid"]["minimal_policies"] == [(25.0, 100.0), (50.0, 50.0)]
    assert result["pairwise_grid"]["indirect_at_50_50"] == 6
    assert len(result["coherent_speed"]["cases"]) == 4
    assert (
        len({row["target_longitude"] for row in result["coherent_speed"]["cases"]}) == 2
    )
    assert result["coherent_speed"]["all_cases"]["status"] == "unresolved"
    assert result["coherent_speed"]["positive_cases"]["status"] == "bounded"


def test_source_owner_and_snapshot_are_bound(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Reject another checkout or a changed pinned synthetic producer."""
    from bijux_pollenomics_dev.lra_validation import joint_age_scenarios as account

    with pytest.raises(ValueError, match="another checkout"):
        account.inspect_source(tmp_path, tmp_path / "unused")
    root = Path(__file__).resolve().parents[5]
    target = (root / (account.PROP + "network/codec.py")).resolve()
    read = Path.read_bytes

    def changed(path: Path) -> bytes:
        original = read(path)
        return original + b"\n" if path.resolve() == target else original

    monkeypatch.setattr(Path, "read_bytes", changed)
    with pytest.raises(ValueError, match="producer changed"):
        account._snapshots(root)


def test_policy_roster_refuses_missing_and_foreign_edges() -> None:
    """Do not extend pairwise graph claims to undeclared scenarios or IDs."""
    from bijux_pollenomics_dev.lra_validation import joint_age_scenarios as account
    from bijux_pollenomics_dev.lra_validation import propagation_challenge

    report: Any = propagation_challenge.build_propagation_challenge()
    events = {
        spec[0]: account._event(spec).event_id for spec in propagation_challenge._EVENTS
    }
    with pytest.raises(ValueError, match="grid changed"):
        account._policy_grid(report | {"scenarios": report["scenarios"][:-1]}, events)
    import copy

    altered = copy.deepcopy(report)
    candidate = next(row for row in altered["scenarios"] if row["directed_candidates"])
    candidate["directed_candidates"][0]["target_event_id"] = "foreign-event"
    with pytest.raises(ValueError, match="edge roster"):
        account._policy_grid(altered, events)


def test_checker_changed_during_replay_is_refused(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Preserve one resolved checker identity across all source batches."""
    from bijux_pollenomics_dev.lra_validation import joint_age_scenarios as account

    checker = tmp_path / "checker"
    checker.write_bytes(b"before")
    calls = 0

    def change(
        path: Path,
        cases: list[dict[str, object]],
        scenarios: list[dict[str, object]],
        possible: bool,
    ) -> None:
        nonlocal calls
        assert path == checker.resolve()
        assert len(cases) == 8282 and len(scenarios) == 2 and possible is False
        calls += 1
        checker.write_bytes(b"after")

    monkeypatch.setattr(account, "_send", change)
    with pytest.raises(ValueError, match="checker changed during replay"):
        account.inspect_source(Path(__file__).resolve().parents[5], checker)
    assert calls == 1


def test_speed_zero_crossing_without_zero_case_is_unresolved() -> None:
    """Positive and reversed cases do not certify a continuous lag interval."""
    result = speed_bounds([(1.0, 100, 99), (2.0, 100, 101)], complete=True)
    assert result["status"] == "unresolved"
    assert result["zero_lags"] == 0
    assert result["reversed_lags"] == 1


def test_source_interval_change_is_refused(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Do not enumerate hard-coded dates against a different native interval."""
    from dataclasses import replace

    from bijux_pollenomics_dev.lra_validation import joint_age_scenarios as account

    checker = tmp_path / "checker"
    checker.write_bytes(b"unused")
    original = account._event

    def changed(spec: tuple[str, str, str, float, float, float, str]) -> Any:
        event = original(spec)
        return replace(event, older_bp=5521) if spec[0] == "boundary-fi" else event

    monkeypatch.setattr(account, "_event", changed)
    with pytest.raises(ValueError, match="uncertain source intervals changed"):
        account.inspect_source(Path(__file__).resolve().parents[5], checker)
