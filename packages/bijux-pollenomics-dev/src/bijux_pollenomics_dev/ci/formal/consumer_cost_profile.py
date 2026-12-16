"""Derive advisory consumer costs from independently qualified shard evidence.

The caller must authenticate the workflow run and confirm that the audit,
reference collection and each worker job succeeded. Retained artifacts and
receipts do not authenticate their origin or the runner.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
from statistics import mean
from xml.etree import ElementTree

from bijux_pollenomics_dev.ci.formal.consumer_aggregation import (
    validate_distributed_results,
)
from bijux_pollenomics_dev.ci.formal.consumer_shards import ConsumerPlan, parse_plan


def _read_qualified_run(
    directory: Path, *, head: str
) -> tuple[ConsumerPlan, dict[str, float]]:
    """Validate one artifact snapshot and return its plan and durations in seconds."""
    reference = (directory / "formal-reference-plan/plan.json").read_bytes()
    plan = parse_plan(reference)
    audit = directory / "formal-audit"
    expected = {f"formal-consumer-{index}" for index in range(len(plan.assignments))}
    actual = {path.name for path in directory.glob("formal-consumer-*")}
    if actual != expected:
        raise ValueError("Consumer shard directories are missing or unexpected")
    shards = tuple(
        (
            (shard / "plan.json").read_bytes(),
            (shard / "junit.xml").read_bytes(),
            (shard / "observation.json").read_bytes(),
        )
        for shard in (
            directory / f"formal-consumer-{index}"
            for index in range(len(plan.assignments))
        )
    )
    validate_distributed_results(
        head=head,
        build_receipt=(audit / "build.json").read_bytes(),
        audit_receipt=(audit / "audit.json").read_bytes(),
        reference_plan=reference,
        shards=shards,
    )
    observed: dict[str, float] = {}
    for _, raw, _ in shards:
        for case in ElementTree.fromstring(raw).iter("testcase"):
            if case.find("skipped") is not None:
                continue
            prop = case.find("./properties/property[@name='formal_nodeid']")
            if prop is None or "value" not in prop.attrib:
                raise ValueError("Qualified test identity is absent")
            try:
                elapsed = float(case.attrib["time"])
            except (KeyError, ValueError) as error:
                raise ValueError(
                    "Consumer test duration is missing or invalid"
                ) from error
            if not 0 <= elapsed < float("inf"):
                raise ValueError("Consumer test duration is invalid")
            observed[prop.attrib["value"]] = elapsed
    return plan, observed


def read_run(directory: Path, *, head: str) -> dict[str, float]:
    """Return successful node durations in seconds from one qualified run."""
    return _read_qualified_run(directory, head=head)[1]


def cost_hints(runs: list[dict[str, float]]) -> dict[str, int]:
    """Round mean seconds to decisecond weights for repeatedly observed slow tests."""
    if len(runs) < 2:
        raise ValueError("At least two hosted observations are required")
    if not runs[0] or any(set(run) != set(runs[0]) for run in runs[1:]):
        raise ValueError(
            "Hosted observations require the same nonempty set of observed tests"
        )
    values: dict[str, list[float]] = defaultdict(list)
    for run in runs:
        for node, seconds in run.items():
            values[node].append(seconds)
    return {
        node: max(1, round(mean(times) * 10))
        for node, times in sorted(values.items())
        if max(times) >= 3
    }


def build_report(head: str, inputs: list[tuple[str, Path]]) -> dict[str, object]:
    """Describe qualified observations and their advisory decisecond weights.

    Workflow run IDs must be distinct even across attempts. The caller
    independently authenticates run labels, job success and artifact provenance.
    """
    if len(inputs) < 2:
        raise ValueError("At least two hosted observations are required")
    labels = [label for label, _ in inputs]
    if any(re.fullmatch(r"[1-9][0-9]*:[1-9][0-9]*", label) is None for label in labels):
        raise ValueError("Run labels must contain positive run and attempt numbers")
    run_ids = [label.partition(":")[0] for label in labels]
    directories = [directory.resolve(strict=True) for _, directory in inputs]
    if len(set(run_ids)) != len(run_ids) or len(set(directories)) != len(directories):
        raise ValueError(
            "Repeated workflow run IDs or artifact directories are not independent observations"
        )
    qualified = [_read_qualified_run(directory, head=head) for directory in directories]
    plans = [plan for plan, _ in qualified]
    signature = (plans[0].nodes, plans[0].required, plans[0].checkers)
    if any(
        (plan.nodes, plan.required, plan.checkers) != signature for plan in plans[1:]
    ):
        raise ValueError(
            "Reference collections or checker ownership differ across runs"
        )
    observations = [observed for _, observed in qualified]
    return {
        "schema_version": "formal-consumer-advisory-cost-profile.v1",
        "checkout_sha": head,
        "test_duration_unit": "seconds",
        "weight_unit": "deciseconds",
        "slow_test_threshold_seconds": 3,
        "eligible_observations": "identical successful-node sets in every qualified run",
        "runs": [
            {"run_attempt": label, "observed_tests": len(observed)}
            for label, observed in zip(labels, observations, strict=True)
        ],
        "hints": cost_hints(observations),
    }


def main() -> None:
    """Print advisory weights from independently qualified hosted artifacts."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--head", required=True, help="expected workflow checkout SHA")
    parser.add_argument(
        "--run",
        action="append",
        nargs=2,
        required=True,
        metavar=("RUN:ATTEMPT", "DIRECTORY"),
    )
    args = parser.parse_args()
    inputs = [(label, Path(directory)) for label, directory in args.run]
    print(json.dumps(build_report(args.head, inputs), indent=2))


if __name__ == "__main__":
    main()
