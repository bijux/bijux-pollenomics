"""Compare full and pack-restored distributed consumer evidence."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .consumer_aggregation import validate_distributed_results
from .consumer_shards import CURRENT_PLACEMENT, PLAN_MULTI_CHECKER, _junit_cases

Shard = tuple[bytes, bytes, bytes]


def compare(
    *,
    head: str,
    build_receipt: bytes,
    audit_receipt: bytes,
    reference_plan: bytes,
    full: tuple[Shard, ...],
    packed: tuple[Shard, ...],
    expected_placement: str | None = None,
    expected_schema: str | None = None,
) -> dict[str, int]:
    """Require audited coverage and identical per-node skip dispositions."""
    for shards in (full, packed):
        validate_distributed_results(
            head=head,
            build_receipt=build_receipt,
            audit_receipt=audit_receipt,
            reference_plan=reference_plan,
            shards=shards,
            expected_placement=expected_placement,
            expected_schema=expected_schema,
        )
    full_cases = {
        node: skipped for _, junit, _ in full for node, skipped in _junit_cases(junit)
    }
    packed_cases = {
        node: skipped for _, junit, _ in packed for node, skipped in _junit_cases(junit)
    }
    if full_cases != packed_cases:
        raise ValueError("Full and packed consumer skip dispositions differ")
    return {"tests": len(full_cases), "skipped": sum(full_cases.values())}


def _shards(paths: list[Path]) -> tuple[Shard, ...]:
    return tuple(
        (
            (path / "plan.json").read_bytes(),
            (path / "junit.xml").read_bytes(),
            (path / "observation.json").read_bytes(),
        )
        for path in paths
    )


def main() -> None:
    """Compare ordered shard artifacts against the same audit and reference."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--head", required=True)
    parser.add_argument("--audit", type=Path, required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--full", type=Path, action="append", required=True)
    parser.add_argument("--packed", type=Path, action="append", required=True)
    args = parser.parse_args()
    result = compare(
        head=args.head,
        build_receipt=(args.audit / "build.json").read_bytes(),
        audit_receipt=(args.audit / "audit.json").read_bytes(),
        reference_plan=args.reference.read_bytes(),
        full=_shards(args.full),
        packed=_shards(args.packed),
        expected_placement=CURRENT_PLACEMENT,
        expected_schema=PLAN_MULTI_CHECKER,
    )
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
