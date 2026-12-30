"""Validate consumer results against the independently audited build.

The caller must also require success of the audit job and every worker job from
this workflow run. This module verifies their retained identities and results;
it does not authenticate the runner or the artifact service.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from .consumer_shards import (
    CURRENT_PLACEMENT,
    PLAN_MULTI_CHECKER,
    parse_plan,
    result_from_observation,
    validate_results,
)
from .consumer_skips import validate_declared_skips


def validate_distributed_results(
    *,
    head: str,
    build_receipt: bytes,
    audit_receipt: bytes,
    reference_plan: bytes,
    shards: tuple[tuple[bytes, bytes, bytes], ...],
    expected_placement: str | None = None,
    expected_schema: str | None = None,
) -> None:
    """Require one complete plan and result per shard for the audited build."""
    if type(build_receipt) is not bytes or not build_receipt:
        raise ValueError("Audited build receipt is missing")
    digest = hashlib.sha256(build_receipt).hexdigest()

    def unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Audit receipt has duplicate fields")
            result[key] = value
        return result

    try:
        audit = json.loads(audit_receipt, object_pairs_hook=unique)
    except (UnicodeDecodeError, json.JSONDecodeError, TypeError) as error:
        raise ValueError("Audit receipt is invalid") from error
    if audit != {"status": "passed", "build_receipt": digest}:
        raise ValueError("Audit does not certify the retained build receipt")
    if type(shards) is not tuple or not shards:
        raise ValueError("Distributed consumer results are missing")
    plans = tuple(parse_plan(item[0]) for item in shards)
    plan = plans[0]
    if expected_placement is not None and plan.placement != expected_placement:
        raise ValueError("Consumer placement profile differs from required profile")
    if expected_schema is not None and plan.schema != expected_schema:
        raise ValueError("Consumer plan schema differs from required schema")
    if parse_plan(reference_plan) != plan:
        raise ValueError("Worker collection differs from the full-checkout reference")
    if any(candidate != plan for candidate in plans) or len(shards) != len(
        plan.assignments
    ):
        raise ValueError("Distributed consumers disagree on the complete plan")
    results = tuple(
        result_from_observation(
            plan=plan, shard=index, exit_code=0, junit=junit, raw=observation
        )
        for index, (_, junit, observation) in enumerate(shards)
    )
    validate_results(plan, results, head=head, receipt_sha256=digest)
    for _, junit, _ in shards:
        validate_declared_skips(junit)


def main() -> None:
    """Validate the ordered artifacts from one successful workflow run."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--head", required=True)
    parser.add_argument("--audit", type=Path, required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--shard", type=Path, action="append", required=True)
    args = parser.parse_args()
    shards = tuple(
        (
            (path / "plan.json").read_bytes(),
            (path / "junit.xml").read_bytes(),
            (path / "observation.json").read_bytes(),
        )
        for path in args.shard
    )
    validate_distributed_results(
        head=args.head,
        build_receipt=(args.audit / "build.json").read_bytes(),
        audit_receipt=(args.audit / "audit.json").read_bytes(),
        reference_plan=args.reference.read_bytes(),
        shards=shards,
        expected_placement=CURRENT_PLACEMENT,
        expected_schema=PLAN_MULTI_CHECKER,
    )
    print(
        f"Validated {len(shards)} distributed consumer shards against the audited build."
    )


if __name__ == "__main__":
    main()
