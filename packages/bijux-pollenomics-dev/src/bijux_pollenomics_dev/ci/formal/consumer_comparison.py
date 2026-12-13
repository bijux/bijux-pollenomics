"""Compare serial and experimental shard results without asserting proof validity."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from xml.etree import ElementTree

from .consumer_shards import (
    ConsumerPlan,
    _junit_cases,
    parse_plan,
    resolve_registry_node,
)


def compare_results(
    plan: ConsumerPlan, serial: bytes, shards: tuple[bytes, ...]
) -> dict[str, int]:
    """Require the serial collection and per-node skip dispositions to agree."""
    if len(serial) > 16 * 1024 * 1024 or b"<!DOCTYPE" in serial.upper():
        raise ValueError("Serial JUnit is invalid or too large")
    try:
        root = ElementTree.fromstring(serial)
    except ElementTree.ParseError as error:
        raise ValueError("Serial JUnit is malformed") from error
    if root.tag not in {"testsuite", "testsuites"}:
        raise ValueError("Serial JUnit root is invalid")
    for suite in root.iter("testsuite"):
        entries = list(suite.iter("testcase"))
        counts = {
            "tests": len(entries),
            "failures": sum(case.find("failure") is not None for case in entries),
            "errors": sum(case.find("error") is not None for case in entries),
            "skipped": sum(case.find("skipped") is not None for case in entries),
        }
        for label, count in counts.items():
            value = suite.get(label)
            if value is not None and (
                not value.isascii() or not value.isdecimal() or int(value) != count
            ):
                raise ValueError("Serial JUnit summary differs from its cases")
    serial_cases = []
    for case in root.iter("testcase"):
        module, name = case.get("classname"), case.get("name")
        if (
            not module
            or not name
            or any(case.find(kind) is not None for kind in ("failure", "error"))
        ):
            raise ValueError("Serial test identity or result is invalid")
        node = resolve_registry_node(plan.nodes, module, name)
        serial_cases.append((node, case.find("skipped") is not None))
    if tuple(node for node, _ in serial_cases) != plan.nodes:
        raise ValueError("Serial results differ from the ordered collection")
    if len(shards) != len(plan.assignments):
        raise ValueError("Shard result count differs")
    observed: dict[str, bool] = {}
    for raw, assignment in zip(shards, plan.assignments, strict=True):
        cases = _junit_cases(raw)
        if len(cases) != len(assignment) or {n for n, _ in cases} != set(assignment):
            raise ValueError("Shard results differ from their assignment")
        for node, skipped in cases:
            if node in observed:
                raise ValueError("Shard test appears more than once")
            observed[node] = skipped
    if observed != dict(serial_cases):
        raise ValueError("Serial and shard skip dispositions differ")
    if any(observed[node] for node in plan.required):
        raise ValueError("Required test was skipped")
    return {"test_count": len(serial_cases), "skipped_count": sum(observed.values())}


def main() -> None:
    """Compare serial and sharded consumer results from the command line."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", required=True, type=Path)
    parser.add_argument("--serial", required=True, type=Path)
    parser.add_argument("--shard", required=True, type=Path, action="append")
    args = parser.parse_args()
    plan = parse_plan(args.plan.read_bytes())
    comparison = compare_results(
        plan, args.serial.read_bytes(), tuple(path.read_bytes() for path in args.shard)
    )
    print(json.dumps(comparison, sort_keys=True))


if __name__ == "__main__":
    main()
