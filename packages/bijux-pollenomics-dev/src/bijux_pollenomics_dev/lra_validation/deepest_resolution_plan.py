"""Conditional zero-resolution plans for source-owned deepest detections."""

from dataclasses import dataclass
import json
from pathlib import Path
import subprocess
from typing import Any

from bijux_pollenomics_dev.lra_validation.deepest_pollen import deepest_possibilities


@dataclass(frozen=True)
class ZeroResolutionPlan:
    """What remains if the selected unknown cells are reported zero."""

    remaining_predecessors: tuple[str, ...]
    selected_outside_predecessors: tuple[str, ...]
    reported_positive_unique: bool | None


MAX_PLAN_BATCH = 1024
PlanInput = tuple[tuple[bool | None, ...], tuple[str, ...], tuple[str, ...]]


def _prepare_plan(
    states: tuple[bool | None, ...],
    sample_ids: tuple[str, ...],
    selected: tuple[str, ...],
) -> tuple[ZeroResolutionPlan, dict[str, object]]:
    """Bind one conditional plan to its identity axis and checker request."""
    if (
        len(sample_ids) != len(states)
        or any(type(v) is not str or not v for v in sample_ids)
        or len(set(sample_ids)) != len(sample_ids)
    ):
        raise ValueError("Sample identity axis differs")
    if any(type(v) is not str for v in selected) or len(set(selected)) != len(selected):
        raise ValueError("Selected sample identities differ")
    result = deepest_possibilities(states)
    by_id = dict(zip(sample_ids, states, strict=True))
    if any(v not in by_id or by_id[v] is not None for v in selected):
        raise ValueError("Plan must select existing unknown cells")
    chosen = set(selected)
    pending = tuple(
        sample_ids[i] for i in result.earlier_unknowns if sample_ids[i] not in chosen
    )
    relevant = {sample_ids[i] for i in result.earlier_unknowns}
    extra = tuple(v for v in selected if v not in relevant)
    mask = [v in chosen for v in sample_ids]
    request = {
        "values": [0 if v is None else 2 if v else 1 for v in states],
        "mask": mask,
        "remaining": len(pending),
        "reported": result.first_reported_positive,
    }
    plan = ZeroResolutionPlan(
        pending, extra, None if result.first_reported_positive is None else not pending
    )
    return plan, request


def _check_requests(requests: object, checker: Path) -> None:
    response = subprocess.run(
        [str(checker)],
        input=json.dumps(requests).encode(),
        capture_output=True,
        check=False,
        timeout=60,
    )
    if (response.returncode, response.stdout) != (0, b"accepted\n"):
        raise ValueError("Formal zero-resolution plan checker refused")


def checked_zero_resolution_plan(
    states: tuple[bool | None, ...],
    sample_ids: tuple[str, ...],
    selected: tuple[str, ...],
    checker: Path,
) -> ZeroResolutionPlan:
    """Check a hypothetical plan without modifying or imputing source cells."""
    plan, request = _prepare_plan(states, sample_ids, selected)
    _check_requests(request, checker)
    return plan


def checked_zero_resolution_plans(
    inputs: tuple[PlanInput, ...], checker: Path
) -> tuple[ZeroResolutionPlan, ...]:
    """Check every plan together and return no results if any is refused."""
    if not inputs or len(inputs) > MAX_PLAN_BATCH:
        raise ValueError("Plan batch must contain between one and 1024 requests")
    prepared = tuple(
        _prepare_plan(states, sample_ids, selected)
        for states, sample_ids, selected in inputs
    )
    _check_requests([request for _, request in prepared], checker)
    return tuple(plan for plan, _ in prepared)


def _source_readiness(repository: Path) -> dict[str, Any]:
    from bijux_pollenomics_dev.lra_validation.deepest_pollen import (
        _depth_diagnostics,
        _validated_source_readiness,
    )

    source = _validated_source_readiness(repository)
    _depth_diagnostics(source)
    return source


def _source_plan_input(
    source: dict[str, Any], site_id: str, variable_id: str, selected: tuple[str, ...]
) -> PlanInput:
    sites = [row for row in source["sites"] if row["site_id"] == site_id]
    if len(sites) != 1:
        raise ValueError("Source site identity differs")
    inventories = [
        row
        for row in sites[0]["feature_sample_inventories"]
        if row["variable_id"] == variable_id
    ]
    if len(inventories) != 1:
        raise ValueError("Source variable identity differs")
    rows = inventories[0]["rows"]
    sample_ids = tuple(row["sample_id"] for row in rows)
    states = tuple(
        None if row["observation"] is None else row["observation"]["source_value"] > 0
        for row in rows
    )
    return states, sample_ids, selected


def _source_plan_result(
    source: dict[str, Any],
    site_id: str,
    variable_id: str,
    selected: tuple[str, ...],
    plan: ZeroResolutionPlan,
) -> dict[str, object]:
    return {
        "source_identity": source["source_identity"],
        "site_id": site_id,
        "variable_id": variable_id,
        "selected_unknown_sample_ids": list(selected),
        "remaining_predecessor_sample_ids": list(plan.remaining_predecessors),
        "selected_outside_predecessors": list(plan.selected_outside_predecessors),
        "reported_positive_unique": plan.reported_positive_unique,
        "assumption": "Selected unknown cells hypothetically resolve to zero; all other unknowns remain independently completable.",
        "limitations": "No source counts are imputed; checker and source-to-cell execution are not formally verified; no dated or ecological event is established.",
    }


def source_zero_resolution_plan(
    repository: Path,
    site_id: str,
    variable_id: str,
    selected: tuple[str, ...],
    checker: Path,
) -> dict[str, object]:
    """Bind a hypothetical plan to a reconstructed retained source inventory."""
    source = _source_readiness(repository)
    states, sample_ids, chosen = _source_plan_input(
        source, site_id, variable_id, selected
    )
    plan = checked_zero_resolution_plan(states, sample_ids, chosen, checker)
    return _source_plan_result(source, site_id, variable_id, selected, plan)


def source_zero_resolution_plans(
    repository: Path,
    selections: tuple[tuple[str, str, tuple[str, ...]], ...],
    checker: Path,
) -> tuple[dict[str, object], ...]:
    """Bind and check source plans together after one source reconstruction."""
    if not selections or len(selections) > MAX_PLAN_BATCH:
        raise ValueError("Plan batch must contain between one and 1024 requests")
    source = _source_readiness(repository)
    inputs = tuple(
        _source_plan_input(source, site, variable, selected)
        for site, variable, selected in selections
    )
    plans = checked_zero_resolution_plans(inputs, checker)
    return tuple(
        _source_plan_result(source, site, variable, selected, plan)
        for (site, variable, selected), plan in zip(selections, plans, strict=True)
    )


def main() -> None:
    """Report a source-bound hypothetical zero-resolution plan as JSON."""
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path, help="Pollenomics repository root")
    parser.add_argument("--site", required=True, help="Native source site identity")
    parser.add_argument(
        "--variable", required=True, help="Native source variable identity"
    )
    parser.add_argument(
        "--select",
        action="append",
        default=[],
        help="Unknown sample identity to resolve as zero; may be repeated",
    )
    parser.add_argument(
        "--checker",
        type=Path,
        required=True,
        help="Trusted compiled resolution-plan checker",
    )
    args = parser.parse_args()
    print(
        json.dumps(
            source_zero_resolution_plan(
                args.repository.resolve(),
                args.site,
                args.variable,
                tuple(args.select),
                args.checker.resolve(),
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
