"""One scoped outcome is shared by all competing held-out comparisons."""

from __future__ import annotations

from dataclasses import replace
import json
from typing import Any

import pytest

from bijux_pollenomics.analysis.lra_validation.contracts import ValidationRefusal
from bijux_pollenomics.analysis.lra_validation.evaluation.api import (
    evaluate_final,
    validate_evaluation_policy,
)
from bijux_pollenomics.analysis.lra_validation.evaluation.scoring import (
    _evaluate_authenticated_final,
)

from .support import (
    ACCESS,
    bind_prediction,
    policy_payload,
    rows_fixture,
    scope_fixture,
)


def _comparison() -> tuple[Any, Any, tuple[Any, ...]]:
    scope = scope_fixture()
    payload = policy_payload(scope)
    payload["cells"].append(
        dict(
            payload["cells"][0],
            cell_id="other-vegetation",
            model_id="other",
            baseline_id="other-mean",
        )
    )
    policy = validate_evaluation_policy(
        payload, scope=scope, first_test_access_at=ACCESS
    )
    rows = []
    for row in rows_fixture(scope):
        rows.append(row)
        if row.target == "vegetation_cover":
            rows.append(
                bind_prediction(
                    replace(
                        row,
                        model_id="other" if row.model_id == "model" else "other-mean",
                    )
                )
            )
    return policy, scope, tuple(rows)


@pytest.mark.parametrize("authenticated", [False, True])
@pytest.mark.parametrize("field", ["values", "axes", "reference", "kind", "support"])
def test_competing_pairs_refuse_different_outcomes(
    authenticated: bool, field: str
) -> None:
    policy, scope, rows = _comparison()
    changed = []
    for row in rows:
        if row.record_id == "p2" and row.model_id in {"other", "other-mean"}:
            if field == "values":
                row = replace(row, observation=(("a", 0.4), ("b", 0.6)))
            elif field == "axes":
                row = replace(row, observation=(("a", 0.6), ("c", 0.4)))
            elif field == "reference":
                row = replace(row, observation_reference_id="another-reference")
            elif field == "kind":
                row = replace(row, observation_kind="other-kind")
            else:
                row = replace(
                    row,
                    observation_support=replace(row.observation_support, radius_m=11),
                )
        changed.append(row)
    scorer = _evaluate_authenticated_final if authenticated else evaluate_final
    with pytest.raises(ValidationRefusal, match="Shared held-out observation"):
        scorer(policy, scope=scope, rows=tuple(changed))


@pytest.mark.parametrize("authenticated", [False, True])
def test_reordering_named_values_and_rows_preserves_scoring(
    authenticated: bool,
) -> None:
    policy, scope, rows = _comparison()
    scorer = _evaluate_authenticated_final if authenticated else evaluate_final
    expected = scorer(policy, scope=scope, rows=rows)
    reordered = tuple(
        replace(row, observation=tuple(reversed(row.observation)))
        if row.model_id in {"other", "mean"} and row.observation is not None
        else row
        for row in reversed(rows)
    )
    actual = scorer(policy, scope=scope, rows=reordered)
    assert actual.status == expected.status
    assert (
        json.loads(actual.canonical_result_json)["cells"]
        == json.loads(expected.canonical_result_json)["cells"]
    )


def test_missing_outcome_remains_unscored_without_borrowing_another_pair() -> None:
    policy, scope, rows = _comparison()
    missing = tuple(
        replace(row, observation=None)
        if row.record_id == "p2" and row.model_id in {"other", "other-mean"}
        else row
        for row in rows
    )
    result = evaluate_final(policy, scope=scope, rows=missing)
    assert "missing_observation" in result.canonical_result_json


def test_authenticated_failure_remains_observation_free() -> None:
    policy, scope, rows = _comparison()
    failed = tuple(
        replace(
            row,
            status="prediction_failed",
            reason="synthetic",
            prediction=None,
            observation=None,
            observation_reference_id=None,
            observation_kind=None,
            observation_support=None,
        )
        if row.record_id == "p2" and row.model_id == "other"
        else row
        for row in rows
    )
    result = _evaluate_authenticated_final(policy, scope=scope, rows=failed)
    assert "prediction_failed" in result.canonical_result_json


def test_distinct_site_and_target_observations_remain_independent() -> None:
    policy, scope, rows = _comparison()
    changed = tuple(
        replace(row, observation=(("a", 0.3), ("b", 0.7)))
        if row.record_id == "p2" and row.target == "vegetation_cover"
        else row
        for row in rows
    )
    # The same site has pollen counts on a separate target and every other
    # site retains its own vegetation observation.
    evaluate_final(policy, scope=scope, rows=changed)
