"""Observation symmetry rules for paired final-evaluation rows."""

from __future__ import annotations

import json
from typing import Any

from ...contracts import required_identity

from ..contracts import EvaluationPolicy, EvaluationRow, EvaluationScope, refuse
from ..policy import validate_evaluation_policy


def assert_final_inputs(
    policy: EvaluationPolicy,
    scope: EvaluationScope,
    rows: tuple[EvaluationRow, ...],
) -> None:
    """Replay the canonical policy and require one immutable typed row ledger."""
    checked = validate_evaluation_policy(
        json.loads(policy.canonical_policy_json),
        scope=scope,
        first_test_access_at=policy.first_test_access_at,
    )
    if checked != policy:
        refuse("Policy object differs from its canonical immutable declaration")
    if not isinstance(rows, tuple) or any(
        not isinstance(row, EvaluationRow) for row in rows
    ):
        refuse("Evaluation requires a complete typed immutable row ledger")


def _observation_fields(row: EvaluationRow) -> tuple[object, ...]:
    """Compare named values by taxon identity rather than entry order."""
    observation: dict[str, Any] | None = None
    if row.observation is not None:
        if not isinstance(row.observation, tuple) or not row.observation:
            refuse("Observations require explicit immutable named taxon entries")
        observation = {}
        for item in row.observation:
            if not isinstance(item, tuple) or len(item) != 2:
                refuse("Malformed observation taxon entry")
            taxon = required_identity(item[0])
            if taxon in observation:
                refuse("Duplicate observation taxon denominator")
            observation[taxon] = item[1]
    return (
        observation,
        row.observation_reference_id,
        row.observation_kind,
        row.observation_support,
    )


def assert_shared_observations(
    scope: EvaluationScope, rows: tuple[EvaluationRow, ...]
) -> None:
    """Bind every supplied outcome to its scoped held-out observation identity."""
    sites = {site.record_id: site for site in scope.sites}
    outcomes: dict[tuple[str, str], tuple[object, ...]] = {}
    for row in rows:
        if row.observation is None:
            continue
        site = sites[row.record_id]
        identity = (
            site.vegetation_observation_id
            if row.target == "vegetation_cover"
            else site.pollen_observation_id
        )
        key = (row.target, identity)
        fields = _observation_fields(row)
        if key in outcomes and outcomes[key] != fields:
            refuse("Shared held-out observation differs across comparisons")
        outcomes[key] = fields


def assert_pair_observations(
    model: EvaluationRow,
    baseline: EvaluationRow,
    *,
    authenticated_failures: bool,
) -> None:
    """Keep predicted pairs symmetric while admitting value-free failed parents."""
    rows = (model, baseline)
    failed = tuple(row for row in rows if row.status == "prediction_failed")
    if authenticated_failures and any(
        any(
            value is not None
            for value in (
                row.observation,
                row.observation_reference_id,
                row.observation_kind,
                row.observation_support,
            )
        )
        for row in failed
    ):
        refuse("Authenticated failed predictions must remain observation-free")
    fields = tuple(_observation_fields(row) for row in rows)
    if fields[0] == fields[1] or (authenticated_failures and failed):
        return
    refuse("Paired baseline and model must use identical observation values/support")
