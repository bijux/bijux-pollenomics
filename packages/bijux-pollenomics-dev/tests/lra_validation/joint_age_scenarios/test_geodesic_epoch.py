"""Separate current geodesic witnesses from the retained historical account."""

from __future__ import annotations

import copy
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import subprocess
from typing import Any

import pytest
import yaml

from bijux_pollenomics_dev.ci.formal import gate
from bijux_pollenomics_dev.lra_validation import joint_age_scenarios as historical
from bijux_pollenomics_dev.lra_validation import (
    joint_age_scenarios_geodesic as geodesic,
)
from bijux_pollenomics_dev.lra_validation import propagation_challenge
from bijux_pollenomics_dev.lra_validation.joint_age_scenarios import speed_bounds

ROOT = Path(__file__).resolve().parents[5]


def test_formal_gate_routes_both_source_epochs() -> None:
    """The current epoch adds coverage without removing the retained consumer."""
    old = "packages/bijux-pollenomics-dev/tests/lra_validation/joint_age_scenarios/test_source.py"
    new = "packages/bijux-pollenomics-dev/tests/lra_validation/joint_age_scenarios/test_geodesic_epoch.py"
    assert old in gate.CONSUMER_ARGS and new in gate.CONSUMER_ARGS
    checker = next(
        item for item in gate.CHECKERS if item.binary == "joint-age-scenario-checker"
    )
    assert (
        "packages.bijux-pollenomics-dev.tests.lra_validation.joint_age_scenarios.test_geodesic_epoch",
        "test_geodesic_epoch_uses_the_audited_joint_age_checker",
    ) in checker.tests
    workflow = yaml.load(
        (ROOT / ".github/workflows/lra-exact-inputs.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    assert (
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/joint_age_scenarios_geodesic.py"
        in workflow["on"]["pull_request"]["paths"]
    )


def test_unattested_checker_is_refused(tmp_path: Path) -> None:
    """An arbitrary executable cannot supply a formal build receipt."""
    fake = tmp_path / "checker"
    fake.write_text("accepted\n")
    with pytest.raises(ValueError):
        geodesic.inspect_geodesic_source(ROOT, fake)


def test_geodesic_report_accounts_for_all_versioned_pairs() -> None:
    """Retain the old report and expose each changed network disposition."""
    before = json.loads((ROOT / historical.REPORT / "report.json").read_bytes())
    current = propagation_challenge.build_propagation_challenge(geodesic_coverage=True)
    assert (
        hashlib.sha256(geodesic._canonical(current)).hexdigest()
        == geodesic.CURRENT_REPORT_SHA256
    )
    result = geodesic.compare_report_epochs(before, current)
    assert result["pair_ledger_entries"] == 896
    assert len(result["membership_transitions"]) == 24
    changed: Any = copy.deepcopy(current)
    changed["scenarios"][0]["complete_pair_ledger"][0]["output"][
        "directional_arrow_allowed"
    ] ^= True
    with pytest.raises(ValueError, match="represented pair decision differs"):
        geodesic.compare_report_epochs(before, changed)
    changed = copy.deepcopy(current)
    changed["scenarios"][0]["complete_pair_ledger"][0]["network_membership"] = "unknown"
    with pytest.raises(ValueError, match="membership transitions differ"):
        geodesic.compare_report_epochs(before, changed)


@pytest.mark.parametrize("module", ("evaluation.py", "pairs.py", "reconciliation.py"))
def test_geodesic_snapshot_rejects_changed_source(
    monkeypatch: pytest.MonkeyPatch, module: str
) -> None:
    """A named producer cannot change silently within the declared epoch."""
    geodesic._snapshot(ROOT)
    target = (ROOT / (historical.PROP + "network/" + module)).resolve()
    read = Path.read_bytes

    def changed(path: Path) -> bytes:
        value = read(path)
        return value + b"\n" if path.resolve() == target else value

    monkeypatch.setattr(Path, "read_bytes", changed)
    with pytest.raises(ValueError, match="geodesic source epoch differs"):
        geodesic._snapshot(ROOT)


def test_current_event_input_producer_is_pinned_independently_of_reference(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The current source is checked without replacing the historical receipt."""
    source = historical.PROP + "event_estimation.py"
    assert geodesic.GEODESIC_REFERENCE_PINS[source] == historical.PINS[source]
    assert geodesic.CURRENT_EVENT_INPUT_PINS[source] != historical.PINS[source]
    target = (ROOT / source).resolve()
    assert (
        hashlib.sha256(target.read_bytes()).hexdigest()
        == geodesic.CURRENT_EVENT_INPUT_PINS[source]
    )
    geodesic._snapshot(ROOT)
    read = Path.read_bytes

    def changed(path: Path) -> bytes:
        value = read(path)
        return value + b"\n" if path.resolve() == target else value

    monkeypatch.setattr(Path, "read_bytes", changed)
    with pytest.raises(ValueError, match="geodesic source epoch differs"):
        geodesic._snapshot(ROOT)


def test_current_documentation_links_preserve_the_historical_account() -> None:
    """Only the two source links differ from the pinned historical document."""
    path = historical.REPORT + "README.md"
    current = (ROOT / path).read_bytes()
    assert (
        hashlib.sha256(current).hexdigest() == geodesic.CURRENT_DOCUMENTATION_PINS[path]
    )
    base = b"https://github.com/bijux/bijux-pollenomics/blob/c1ca7b83112d25ab987b7433db4442d334d66afa/"
    links = (
        b"packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/joint_propagation.py",
        b"packages/bijux-pollenomics-dev/tests/lra_validation/test_joint_propagation.py",
    )
    for link in links:
        assert current.count(base + link) == 1
        current = current.replace(base + link, b"../../../../" + link)
    assert hashlib.sha256(current).hexdigest() == geodesic.GEODESIC_REFERENCE_PINS[path]
    assert geodesic.GEODESIC_REFERENCE_PINS[path] == historical.PINS[path]


def test_geodesic_epoch_uses_the_audited_joint_age_checker() -> None:
    """Run represented cases only under an authenticated formal build."""
    checker = os.environ.get("BIJUX_LRA_JOINT_AGE_SCENARIO_CHECKER")
    if not checker:
        pytest.skip("BIJUX_LRA_JOINT_AGE_SCENARIO_CHECKER is not configured")
    result = geodesic.inspect_geodesic_source(ROOT, Path(checker))
    assert result["checker_binding"] == "audited_formal_build_receipt"
    assert result["pair_decision_field"] == "directional_arrow_allowed"
    assert result["ledger_compared_fields"] == list(geodesic.DECISION_FIELDS)
    assert result["current_pair_search_pins"] == geodesic.CURRENT_PAIR_SEARCH_PINS
    assert result["reference_geodesic_pair_source_sha256"] == (
        "6e3bee55a58cfa931d29e6bd2f85528b860c88916dbf515e41c4b3a8a9ff0158"
    )
    assert result["source_hashing"] == "before_and_after_not_atomic"
    assert result["age_scenarios"] == 4141
    assert result["policy_cases"] == 8282
    assert result["pair_decisions"] == {"total": 115948, "allowed": 67792}
    assert (
        result["decision_sha256"]
        == "ad26db4a15cb406194dd0905243df2451eb469b52cd7e978f472c8e97de9b964"
    )
    assert (
        result["case_sha256"]
        == "b2ef8f6276ece91ba5baa45e20c9f4768d2e5e7c884bb3ebdd958a2a9d8cd357"
    )
    assert len(result["comparison"]["membership_transitions"]) == 24


def test_current_finite_checker_boundaries_and_unshared_middle() -> None:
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


def test_current_coherent_speed_refusals_and_exact_represented_ratio() -> None:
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


def test_current_policy_roster_refuses_missing_and_foreign_edges() -> None:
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


def test_current_speed_zero_crossing_without_zero_case_is_unresolved() -> None:
    """Positive and reversed cases do not certify a continuous lag interval."""
    result = speed_bounds([(1.0, 100, 99), (2.0, 100, 101)], complete=True)
    assert result["status"] == "unresolved"
    assert result["zero_lags"] == 0
    assert result["reversed_lags"] == 1


def test_current_source_interval_change_is_refused(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from dataclasses import replace

    build = tmp_path
    checker = build / ".lake/build/bin/joint-age-scenario-checker"
    checker.parent.mkdir(parents=True)
    checker.write_bytes(b"checker")
    monkeypatch.setattr(gate, "_owned_root", lambda _: build)
    monkeypatch.setattr(gate, "validate_audit_receipt", lambda *_: None)
    monkeypatch.setattr(gate, "validate_checker_loader_environment", lambda *_: None)
    original = historical._event

    def changed(spec: tuple[Any, ...]) -> Any:
        event = original(spec)
        return replace(event, older_bp=5521) if spec[0] == "boundary-fi" else event

    monkeypatch.setattr(historical, "_event", changed)
    with pytest.raises(ValueError, match="source intervals changed"):
        geodesic.inspect_geodesic_source(ROOT, checker)


def test_current_checker_change_is_refused(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    build = tmp_path
    checker = build / ".lake/build/bin/joint-age-scenario-checker"
    checker.parent.mkdir(parents=True)
    checker.write_bytes(b"before")
    monkeypatch.setattr(gate, "_owned_root", lambda _: build)
    monkeypatch.setattr(gate, "validate_audit_receipt", lambda *_: None)
    monkeypatch.setattr(gate, "validate_checker_loader_environment", lambda *_: None)

    def change(path: Path, *_: object) -> None:
        path.write_bytes(b"after")

    monkeypatch.setattr(historical, "_send", change)
    with pytest.raises(ValueError, match="checker changed"):
        geodesic.inspect_geodesic_source(ROOT, checker)


def test_current_policy_grid_and_coherent_speed_consumers() -> None:
    report = propagation_challenge.build_propagation_challenge(geodesic_coverage=True)
    named = {spec[0]: historical._event(spec) for spec in propagation_challenge._EVENTS}
    names = {name: event.event_id for name, event in named.items()}
    events = {event.event_id: event for event in named.values()}
    grid = historical._policy_grid(report, names)
    assert grid["minimal_policies"] == [(25.0, 100.0), (50.0, 50.0)]
    assert grid["indirect_at_50_50"] == 6
    speed = historical._coherent_speed(events, names)
    assert len(speed["cases"]) == 4
    assert len({row["target_longitude"] for row in speed["cases"]}) == 2
    assert speed["all_cases"]["status"] == "unresolved"
    assert speed["positive_cases"]["status"] == "bounded"


def test_current_account_refuses_another_checkout(tmp_path: Path) -> None:
    checker = tmp_path / "checker"
    checker.write_bytes(b"checker")
    with pytest.raises(ValueError, match="another checkout"):
        geodesic.inspect_geodesic_source(tmp_path, checker)
