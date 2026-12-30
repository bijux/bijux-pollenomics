"""Synthetic cases exercise reproducible held-out support refusals."""

from __future__ import annotations

from dataclasses import replace
import json
import os
import subprocess
import sys

import pytest

from bijux_pollenomics.analysis.lra_validation.contracts import ValidationRefusal
from bijux_pollenomics.analysis.lra_validation.evaluation.api import evaluate_final

from .support import scope_fixture, typed_policy_fixture, typed_rows_fixture


@pytest.mark.parametrize(
    ("missing", "time", "near", "reason"),
    [
        (True, True, False, "missing_training_support"),
        (True, False, True, "missing_training_support"),
        (False, True, True, "incompatible_training_time_support"),
    ],
)
def test_training_support_failures_have_a_consistent_priority(
    missing: bool, time: bool, near: bool, reason: str
) -> None:
    scope = scope_fixture()
    first, second, target = scope.sites[:3]
    assert first.support is not None and second.support is not None
    first_support = None if missing else first.support
    if time:
        first_support = replace(first.support, older_bp=101)
        if missing:
            second = replace(second, support=replace(second.support, older_bp=101))
            first_support = None
    if near:
        second = replace(second, support=target.support)
    scope = replace(
        scope, sites=(replace(first, support=first_support), second, *scope.sites[2:])
    )
    result = evaluate_final(
        typed_policy_fixture(scope), scope=scope, rows=typed_rows_fixture(scope)
    )
    payload = json.loads(result.canonical_result_json)
    assert all(
        row["status"] == reason
        for row in payload["row_statuses"]
        if row["key"][1] == "p2"
    )


def test_canonical_refusal_receipts_ignore_hash_seed_and_input_order() -> None:
    program = """
from dataclasses import replace
from importlib import import_module
import json, sys
sys.path[:0] = json.loads(sys.argv[1])
support = import_module(sys.argv[2] + '.support')
from bijux_pollenomics.analysis.lra_validation.evaluation.api import evaluate_final
scope = support.scope_fixture()
a, b = scope.sites[:2]
assert b.support is not None
scope = replace(scope, sites=(replace(a, support=None), replace(b, support=replace(b.support, older_bp=101)), *scope.sites[2:]))
if sys.argv[3] == 'reverse':
    scope = replace(scope, sites=tuple(reversed(scope.sites)))
rows = support.typed_rows_fixture(scope)
if sys.argv[3] == 'reverse':
    rows = tuple(reversed(rows))
result = evaluate_final(support.typed_policy_fixture(scope), scope=scope, rows=rows)
print(json.dumps({'receipt': result.canonical_result_json, 'sha256': result.result_sha256}))
"""
    outputs = []
    for seed in ("1", "2", "3", "17"):
        for order in ("forward", "reverse"):
            env = dict(os.environ, PYTHONHASHSEED=seed, PYTHONDONTWRITEBYTECODE="1")
            completed = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-c",
                    program,
                    json.dumps(sys.path),
                    __package__ or "",
                    order,
                ],
                env=env,
                check=True,
                capture_output=True,
                text=True,
            )
            outputs.append(json.loads(completed.stdout))
    assert all(value == outputs[0] for value in outputs)
    receipt = json.loads(outputs[0]["receipt"])
    assert {row["status"] for row in receipt["row_statuses"]} == {
        "missing_training_support"
    }


def test_canonical_evidence_still_binds_changed_observations() -> None:
    scope = scope_fixture()
    rows = typed_rows_fixture(scope)
    policy = typed_policy_fixture(scope)
    original = evaluate_final(policy, scope=scope, rows=rows)
    changed = tuple(
        replace(row, observation=(("a", 0.7), ("b", 0.3)))
        if row.record_id == "p2" and row.target == "vegetation_cover"
        else row
        for row in rows
    )
    revised = evaluate_final(policy, scope=scope, rows=changed)
    assert (
        json.loads(original.canonical_result_json)["evidence_sha256"]
        != json.loads(revised.canonical_result_json)["evidence_sha256"]
    )
    assert original.result_sha256 != revised.result_sha256


def test_duplicate_evidence_keys_remain_refused() -> None:
    scope = scope_fixture()
    rows = typed_rows_fixture(scope)
    with pytest.raises(ValidationRefusal, match="duplicate"):
        evaluate_final(typed_policy_fixture(scope), scope=scope, rows=(*rows, rows[0]))
