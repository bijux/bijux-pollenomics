"""Check finite shared-age scenarios on the retained synthetic propagation fixture."""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction
import hashlib
import inspect
import json
import math
from pathlib import Path
import subprocess
from typing import Any

from bijux_pollenomics.analysis.propagation.candidates import (
    CandidatePropagationScenario,
)
from bijux_pollenomics.analysis.propagation.network import (
    PropagationCandidate,
    evaluate_propagation_pair,
)
from bijux_pollenomics_dev.lra_validation import (
    joint_propagation,
    propagation_challenge,
)

DEV = "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/"
PROP = "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/propagation/"
REPORT = "docs/report/synthetic-validation/propagation/"
runtime: Any = propagation_challenge
runtime_joint: Any = joint_propagation
PINS = {
    PROP
    + "network/codec.py": "ea4e7d6de52b4fd8bc56e51bbddbb99c0f40973aeaf1ad68b00f98711678838f",
    PROP
    + "network/models.py": "fc19920496d9b5bd75a83160ba64d93a36f8b27e79c39c7f585f638e3cadb147",
    PROP
    + "candidates/rules.py": "9c49ee87690376c213cd4a19fe46f18151162271be6af02abb6defdb8f1b59c2",
    DEV
    + "propagation_challenge.py": "836ed137a9d963452fc9a48ba16d878cbf85ebac1a9efe9772590ee6541bca9f",
    DEV
    + "joint_propagation.py": "f990af47db9ecd3208b7203dfc0d51ecf498da4fecb50e1021cb552aa79250cc",
    PROP
    + "event_estimation.py": "c5a2435f8393881e8e8ed630ed3a74e62379ff7aa0453c5d80090d57864c733d",
    PROP
    + "network/service.py": "c155665b8a51633b51ad319d6bcead8090eb5ea07c62733066f3a2e3604e3b60",
    PROP
    + "network/evaluation.py": "cd8ae2f6e7aa8a6f7afcdc5eac7d5757d67a5de44fa2e5940c0c0333027648a9",
    REPORT
    + "report.json": "c184576dca6b16896828f0e11132f7559a06e530d78d76a351da7b2cf2dd3a04",
    REPORT
    + "README.md": "c80bc268f19b6cea19b428c9c596e743ae367f31a54c9188956fa3af636515ef",
}


def _snapshots(root: Path) -> dict[str, bytes]:
    data = {path: (root / path).read_bytes() for path in PINS}
    if any(
        hashlib.sha256(data[path]).hexdigest() != digest
        for path, digest in PINS.items()
    ):
        raise ValueError("pinned source or producer changed")
    return data


def _check_owners(root: Path) -> None:
    owners: dict[Any, str] = {
        propagation_challenge.build_propagation_challenge: DEV
        + "propagation_challenge.py",
        propagation_challenge._inputs: DEV + "propagation_challenge.py",
        runtime.estimate_first_observed: PROP + "event_estimation.py",
        runtime.run_propagation_sensitivity: PROP + "network/service.py",
        runtime.evaluate_propagation_pair: PROP + "network/evaluation.py",
        joint_propagation.evaluate_joint_path: DEV + "joint_propagation.py",
        runtime_joint.evaluate_propagation_pair: PROP + "network/evaluation.py",
        runtime_joint.require_same_event_build: PROP + "network/codec.py",
        runtime_joint._event_manifest_digest: PROP + "network/codec.py",
        CandidatePropagationScenario: PROP + "candidates/rules.py",
        PropagationCandidate: PROP + "network/models.py",
        evaluate_propagation_pair: PROP + "network/evaluation.py",
    }
    for owner, relative in owners.items():
        source = inspect.getsourcefile(owner)
        if source is None or Path(source).resolve() != (root / relative).resolve():
            raise ValueError("loaded producer belongs to another checkout")


def _event(spec: tuple[str, str, str, float, float, float, str]) -> Any:
    template, samples = propagation_challenge._inputs(spec)
    event = runtime.estimate_first_observed(samples, event_template=template).event
    if event is None:
        raise ValueError("retained synthetic event was refused")
    return event


def _reachability(edges: set[tuple[str, str]]) -> set[tuple[str, str]]:
    closure = set(edges)
    while True:
        expanded = closure | {
            (source, target)
            for source, middle in closure
            for other, target in closure
            if middle == other and source != target
        }
        if expanded == closure:
            return closure
        closure = expanded


def _policy_grid(report: dict[str, Any], names: dict[str, str]) -> dict[str, Any]:
    passing: list[tuple[float, float]] = []
    indirect = None
    seen: set[tuple[float, float]] = set()
    for row in report["scenarios"]:
        policy = row["scenario"]
        key = (policy["maximum_distance_km"], policy["maximum_lag_years"])
        if key in seen:
            raise ValueError("duplicate policy identity")
        seen.add(key)
        edges = {
            (edge["source_event_id"], edge["target_event_id"])
            for edge in row["directed_candidates"]
        }
        if (
            len(edges) != len(row["directed_candidates"])
            or any(
                source not in names.values()
                or target not in names.values()
                or source == target
                for source, target in edges
            )
            or not all(
                edge["directional_arrow_allowed"] for edge in row["directed_candidates"]
            )
        ):
            raise ValueError("retained policy edge roster is not unique and admitted")
        closure = _reachability(edges)
        if (names["older-no"], names["younger-se"]) in closure:
            passing.append(key)
        if key == (50.0, 50.0):
            indirect = len(closure - edges)
    expected = {
        (distance, lag)
        for distance in (25.0, 50.0, 100.0, 200.0)
        for lag in (50.0, 100.0, 200.0, 500.0)
    }
    if seen != expected or indirect is None:
        raise ValueError("retained policy grid changed")
    minimum = sorted(
        (distance, lag)
        for distance, lag in passing
        if not any(
            (other_distance, other_lag) != (distance, lag)
            and other_distance <= distance
            and other_lag <= lag
            for other_distance, other_lag in passing
        )
    )
    return {"minimal_policies": minimum, "indirect_at_50_50": indirect}


def _path_control() -> tuple[list[dict[str, Any]], bool, dict[str, Any]]:
    """Check pairwise feasibility without inventing a shared middle age."""
    path = [
        _event(("a", "a", "NO", 0, 1250, 1250, "a")),
        _event(("b", "b", "SE", 25, 1100, 1150, "b")),
        _event(("c", "c", "FI", 50, 1000, 1000, "c")),
    ]
    a, b, c = (event.event_id for event in path)
    assignments = [{a: 1250, b: 1100, c: 1000}, {a: 1250, b: 1150, c: 1000}]
    policy = CandidatePropagationScenario("synthetic-joint", 100, 100)
    actual = joint_propagation.evaluate_joint_path(
        path, assignments, scenario=policy, complete=True
    )
    if actual["union_has_path"] is not True or actual["status"] != "impossible":
        raise ValueError("maintained joint-path counterexample changed")
    for assignment, result in zip(assignments, actual["scenarios"], strict=True):
        expected = [
            0 < assignment[a] - assignment[b] <= 100,
            0 < assignment[b] - assignment[c] <= 100,
        ]
        if (
            [status == "definite_candidate" for status in result["pair_statuses"]]
            != expected
            or result["path_feasible"] != all(expected)
            or result["ages_bp"] != assignment
        ):
            raise ValueError(
                "maintained path scenario differs from the declared joint ages"
            )
    rows = [
        {
            "older": values[a],
            "middle": values[b],
            "younger": values[c],
            "firstAllowed": True,
            "secondAllowed": True,
        }
        for values in assignments
    ]
    pair_distances: list[float] = []
    for source, target in zip(path, path[1:], strict=False):
        decision = evaluate_propagation_pair(source, target, scenario=policy)
        if (
            not isinstance(decision, PropagationCandidate)
            or decision.source_event_id != source.event_id
            or decision.target_event_id != target.event_id
            or decision.build_id != source.build_id
            or not decision.directional_arrow_allowed
        ):
            raise ValueError("path source distance, identity or build changed")
        pair_distances.append(decision.distance_km_unrounded)
    if len({event.build_id for event in path}) != 1:
        raise ValueError("path events have different builds")
    receipt = {
        "event_ids": actual["event_ids"],
        "event_manifest_digest": actual["event_manifest_digest"],
        "build_id": path[0].build_id,
        "scenario_id": actual["scenario_id"],
        "maximum_distance_km": actual["maximum_distance_km"],
        "maximum_lag_years": actual["maximum_lag_years"],
        "pair_distances_km": pair_distances,
    }
    return rows, False, receipt


def speed_bounds(
    samples: list[tuple[float, int, int]], *, complete: bool
) -> dict[str, Any]:
    """Bound represented distances per positive lag over declared paired cases.

    Each tuple contains one jointly declared distance and two event ages. A zero
    or reversed lag is reported separately. Completeness is a caller assertion;
    when false the finite extrema do not bound an unknown scenario space.
    """
    if type(complete) is not bool or not samples:
        raise ValueError(
            "a nonempty scenario roster and boolean completeness are required"
        )
    positive: list[Fraction] = []
    zero = reversed_count = 0
    for distance, source, target in samples:
        if (
            type(distance) is not float
            or not math.isfinite(distance)
            or distance < 0
            or type(source) is not int
            or type(target) is not int
        ):
            raise ValueError(
                "distance and age values are outside the represented domain"
            )
        lag = source - target
        if lag == 0:
            zero += 1
        elif lag < 0:
            reversed_count += 1
        else:
            positive.append(Fraction.from_float(distance) / lag)
    return {
        "status": "bounded"
        if complete and positive and not zero and not reversed_count
        else "unresolved",
        "minimum_positive_case": min(positive) if positive else None,
        "maximum_positive_case": max(positive) if positive else None,
        "zero_lags": zero,
        "reversed_lags": reversed_count,
        "declared_complete": complete,
    }


def _send(
    checker: Path,
    cases: list[dict[str, Any]],
    scenarios: list[dict[str, Any]],
    possible: bool,
) -> None:
    for offset in range(0, len(cases), 128):
        payload = {
            "cases": cases[offset : offset + 128],
            "pathScenarios": scenarios,
            "pathLimit": 100,
            "pathPossible": possible,
        }
        completed = subprocess.run(
            [str(checker)],
            input=json.dumps(payload, separators=(",", ":")),
            text=True,
            capture_output=True,
            check=False,
            timeout=60,
        )
        if completed.returncode != 0 or completed.stdout.strip() != "accepted":
            raise ValueError("joint-age checker refused represented scenarios")


def _coherent_speed(events: dict[str, Any], names: dict[str, str]) -> dict[str, Any]:
    """Exercise the real pair consumer on paired age/location alternatives."""
    source = events[names["older-no"]]
    target = events[names["younger-se"]]
    policy = CandidatePropagationScenario("coherent-speed", 100, 500)
    samples: list[tuple[float, int, int]] = []
    cases: list[dict[str, Any]] = []
    for arc_km, target_age in ((25.0, 5500), (50.0, 5550), (25.0, 5600), (50.0, 5650)):
        current = replace(
            target,
            longitude=math.degrees(arc_km * 1000 / 6378137),
            younger_bp=target_age,
            older_bp=target_age,
        )
        result = evaluate_propagation_pair(source, current, scenario=policy)
        if not isinstance(result, PropagationCandidate):
            raise ValueError("synthetic coherent speed pair was refused")
        lag = int(source.younger_bp) - target_age
        if result.directional_arrow_allowed != (lag > 0):
            raise ValueError("pair consumer disagrees with speed lag disposition")
        samples.append(
            (result.distance_km_unrounded, int(source.younger_bp), target_age)
        )
        cases.append(
            {
                "source_event_id": source.event_id,
                "target_event_id": current.event_id,
                "source_latitude": source.latitude,
                "source_longitude": source.longitude,
                "target_latitude": current.latitude,
                "target_longitude": current.longitude,
                "source_age_bp": int(source.younger_bp),
                "target_age_bp": target_age,
                "distance_km_unrounded": result.distance_km_unrounded,
                "candidate_status": result.candidate_status,
            }
        )
    return {
        "cases": cases,
        "all_cases": speed_bounds(samples, complete=True),
        "positive_cases": speed_bounds(samples[:2], complete=True),
    }


def inspect_source(root: Path, checker: Path) -> dict[str, Any]:
    """Replay the pinned synthetic model using one age vector per scenario.

    Before/after hashes are non-atomic, and the compiled checker verifies only
    represented integers and caller-supplied eligibility, not source truth.
    """
    root = root.resolve(strict=True)
    _check_owners(root)
    checker = checker.resolve(strict=True)
    checker_digest = hashlib.sha256(checker.read_bytes()).hexdigest()
    data = _snapshots(root)
    report = json.loads(data[REPORT + "report.json"])
    replay = propagation_challenge.build_propagation_challenge()
    if json.dumps(report, sort_keys=True) != json.dumps(replay, sort_keys=True):
        raise ValueError("current producer differs from retained synthetic report")
    named_events = {spec[0]: _event(spec) for spec in propagation_challenge._EVENTS}
    if len(named_events) != 8:
        raise ValueError("synthetic event roster changed")
    names = {name: event.event_id for name, event in named_events.items()}
    if len(set(names.values())) != len(names):
        raise ValueError("synthetic event identities are aliased")
    events = {event.event_id: event for event in named_events.values()}
    if (
        named_events["boundary-fi"].younger_bp,
        named_events["boundary-fi"].older_bp,
    ) != (5480, 5520) or (
        named_events["outside-dk"].younger_bp,
        named_events["outside-dk"].older_bp,
    ) != (5550, 5650):
        raise ValueError("synthetic uncertain source intervals changed")
    if any(
        event.younger_bp != event.older_bp
        for name, event in named_events.items()
        if name not in {"boundary-fi", "outside-dk"}
    ):
        raise ValueError("a supposedly fixed source age is an interval")
    order = sorted(events)
    indices = {event_id: index for index, event_id in enumerate(order)}
    selected = [
        row
        for row in report["scenarios"]
        if (
            row["scenario"]["maximum_distance_km"],
            row["scenario"]["maximum_lag_years"],
        )
        == (100.0, 100.0)
    ]
    if len(selected) != 1:
        raise ValueError("synthetic reference policy is not unique")
    source_edges = [
        (row["source_event_id"], row["target_event_id"])
        for row in selected[0]["directed_candidates"]
    ]
    if (
        len(source_edges) != 14
        or len(set(source_edges)) != 14
        or any(a not in indices or b not in indices or a == b for a, b in source_edges)
    ):
        raise ValueError("synthetic admitted edge roster changed")
    edges = [
        {"source": indices[a], "target": indices[b], "admitted": True}
        for a, b in source_edges
    ]
    paths, possible, path_receipt = _path_control()
    policies = {
        limit: CandidatePropagationScenario(f"synthetic-joint-{limit}", 100, limit)
        for limit in (50, 100)
    }
    cases: list[dict[str, Any]] = []
    active_counts: dict[int, list[int]] = {50: [], 100: []}
    no_incoming: list[int] = []
    decisions = 0
    for fi in range(5480, 5521):
        for dk in range(5550, 5651):
            ages = {
                event_id: int(event.younger_bp) for event_id, event in events.items()
            }
            ages[names["boundary-fi"]] = fi
            ages[names["outside-dk"]] = dk
            points = {
                event_id: replace(
                    event, younger_bp=ages[event_id], older_bp=ages[event_id]
                )
                for event_id, event in events.items()
            }
            for limit, policy in policies.items():
                surviving: list[tuple[str, str]] = []
                for source, target in source_edges:
                    decision = evaluate_propagation_pair(
                        points[source], points[target], scenario=policy
                    )
                    allowed = (
                        isinstance(decision, PropagationCandidate)
                        and decision.directional_arrow_allowed
                    )
                    expected = 0 < ages[source] - ages[target] <= limit
                    if allowed != expected:
                        raise ValueError(
                            "actual pair decision differs from represented shared ages"
                        )
                    decisions += 1
                    if allowed:
                        surviving.append((source, target))
                roots = len(set(order) - {target for _, target in surviving})
                active_counts[limit].append(len(surviving))
                if limit == 50:
                    no_incoming.append(roots)
                cases.append(
                    {
                        "ages": [ages[event_id] for event_id in order],
                        "edges": edges,
                        "limit": limit,
                        "activeCount": len(surviving),
                        "noIncomingCount": roots,
                    }
                )
    if len(cases) != 8282 or decisions != 115948:
        raise ValueError("synthetic shared-scenario roster changed")
    _send(checker, cases, paths, possible)
    grid = _policy_grid(report, names)
    speeds = _coherent_speed(events, names)
    _check_owners(root)
    if (
        _snapshots(root) != data
        or hashlib.sha256(checker.read_bytes()).hexdigest() != checker_digest
    ):
        raise ValueError("source, producer or checker changed during replay")
    return {
        "checker_sha256": checker_digest,
        "source_pins": PINS,
        "scenarios": len(cases) // 2,
        "pair_decisions": decisions,
        "active_50": (min(active_counts[50]), max(active_counts[50])),
        "active_100": (min(active_counts[100]), max(active_counts[100])),
        "no_incoming_50": (min(no_incoming), max(no_incoming)),
        "joint_path": path_receipt,
        "pairwise_grid": grid,
        "coherent_speed": speeds,
        "scope": "fabricated points and caller-declared finite integer scenarios; endpoint identity checks are non-atomic",
    }


def main() -> None:
    """Write the synthetic source receipt without publishing a report."""
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--checker", type=Path, required=True)
    args = parser.parse_args()
    print(
        json.dumps(
            inspect_source(args.repository, args.checker),
            sort_keys=True,
            indent=2,
            default=str,
        )
    )


if __name__ == "__main__":
    main()
