"""Conditional path checks over caller-declared joint chronology scenarios."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import TypedDict

from bijux_pollenomics.analysis.propagation.candidates import (
    CandidatePropagationScenario,
)
from bijux_pollenomics.analysis.propagation.network import (
    PhenomenonEvent,
    PropagationCandidate,
    evaluate_propagation_pair,
    require_same_event_build,
)
from bijux_pollenomics.analysis.propagation.network.codec import _event_manifest_digest


class ScenarioResult(TypedDict):
    """One declared joint assignment and its pair decisions."""

    ages_bp: dict[str, float]
    pair_statuses: list[str]
    path_feasible: bool


class JointPathResult(TypedDict):
    """Conditional path status and its declared inputs."""

    event_manifest_digest: str
    scenario_id: str
    maximum_distance_km: float
    maximum_lag_years: float
    event_ids: list[str]
    declared_complete: bool
    scenario_count: int
    union_has_path: bool
    status: str
    scenarios: list[ScenarioResult]


def evaluate_joint_path(
    path: Sequence[PhenomenonEvent],
    assignments: Sequence[Mapping[str, float]],
    *,
    scenario: CandidatePropagationScenario,
    complete: bool,
) -> JointPathResult:
    """Evaluate one simple path under each declared shared assignment.

    Completeness is a caller assertion about this finite scenario set, not a
    conclusion about continuous age intervals or the real chronology. Every
    path event receives one age per scenario, reused for both adjacent pairs.
    Pair refusals remain visible and prevent a candidate path.

    Overlapping support IDs under the same chronology claim must use the same
    assigned event age. This is a conservative consistency check: an event may
    list confirmation observations without identifying which one owns its age.
    It does not assign dates to those supporting observations.
    """
    if type(complete) is not bool:
        raise ValueError("complete must be a boolean")
    path = tuple(path)
    assignments = tuple(dict(assignment) for assignment in assignments)
    ids = tuple(event.event_id for event in path)
    if len(ids) < 2 or len(set(ids)) != len(ids):
        raise ValueError("path requires at least two distinct event identities")
    require_same_event_build(path)
    if not assignments and complete:
        raise ValueError("a complete scenario set must be nonempty")
    rows: list[ScenarioResult] = []
    edge_union = [False] * (len(path) - 1)
    feasible: list[bool] = []
    refused = False
    for assignment in assignments:
        if set(assignment) != set(ids):
            raise ValueError(
                "each assignment must cover exactly the path event identities"
            )
        points = []
        observation_ages: dict[tuple[str, str], float] = {}
        for event in path:
            interval = event.interval
            if interval is None or event.comparability_status != "comparable":
                raise ValueError(
                    "path chronology must have comparable bounded intervals"
                )
            age = assignment[event.event_id]
            if isinstance(age, bool) or not isinstance(age, (int, float)):
                raise ValueError("assignment ages must be finite numeric BP years")
            if not interval.younger_bp <= age <= interval.older_bp:
                raise ValueError("assignment age lies outside the event interval")
            for observation_id in event.observation_ids:
                owner = (observation_id, event.chronology_claim_id)
                previous = observation_ages.setdefault(owner, age)
                if previous != age:
                    raise ValueError(
                        "one source observation and chronology claim cannot have conflicting assigned ages"
                    )
            points.append(replace(event, younger_bp=age, older_bp=age))
        statuses = []
        for index, (source, target) in enumerate(zip(points, points[1:], strict=False)):
            decision = evaluate_propagation_pair(source, target, scenario=scenario)
            if isinstance(decision, PropagationCandidate):
                status = decision.candidate_status
                eligible = decision.directional_arrow_allowed
            else:
                status = f"refused:{decision.reason_code}"
                eligible = False
                refused = True
            statuses.append(status)
            edge_union[index] |= eligible
        is_feasible = all(status == "definite_candidate" for status in statuses)
        feasible.append(is_feasible)
        rows.append(
            {
                "ages_bp": {
                    event.event_id: float(assignment[event.event_id])
                    for event in points
                },
                "pair_statuses": statuses,
                "path_feasible": is_feasible,
            }
        )
    status = (
        "refused"
        if refused
        else "unresolved"
        if not complete
        else "robust"
        if all(feasible)
        else "possible"
        if any(feasible)
        else "impossible"
    )
    return {
        "event_manifest_digest": _event_manifest_digest(path),
        "scenario_id": scenario.scenario_id,
        "maximum_distance_km": scenario.maximum_distance_km,
        "maximum_lag_years": scenario.maximum_lag_years,
        "event_ids": list(ids),
        "declared_complete": complete,
        "scenario_count": len(rows),
        "union_has_path": all(edge_union),
        "status": status,
        "scenarios": rows,
    }
