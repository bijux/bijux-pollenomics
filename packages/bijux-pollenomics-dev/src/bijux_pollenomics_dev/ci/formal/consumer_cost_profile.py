"""Derive advisory consumer costs from complete shard JUnit reports."""

import argparse
from collections import defaultdict
import json
from pathlib import Path
from statistics import mean
from typing import Any
from xml.etree import ElementTree

from .consumer_shards import _junit_cases


def read_run(directory: Path) -> dict[str, float]:
    """Read complete matching reports; their authenticity is the caller's responsibility."""
    shards = sorted(directory.glob("formal-consumer-*"))
    if not shards:
        raise ValueError("No consumer shard reports")
    plan: dict[str, Any] | None = None
    observed: dict[str, float] = {}
    reported: set[str] = set()
    for shard in shards:
        candidate = json.loads((shard / "plan.json").read_bytes())
        if plan is None:
            plan = candidate
        elif candidate != plan:
            raise ValueError("Consumer reports use different plans")
        index = int(shard.name.removeprefix("formal-consumer-"))
        assignments = candidate["assignments"]
        if not 0 <= index < len(assignments):
            raise ValueError("Consumer shard index is invalid")
        expected = set(assignments[index])
        if not expected or len(expected) != len(assignments[index]):
            raise ValueError("Consumer shard assignment is invalid")
        seen: set[str] = set()
        raw = (shard / "junit.xml").read_bytes()
        _junit_cases(raw)
        for case in ElementTree.fromstring(raw).iter("testcase"):
            identity = case.find("./properties/property[@name='formal_nodeid']")
            if identity is None or "value" not in identity.attrib:
                raise ValueError("Consumer report lacks a test identity")
            node = identity.attrib["value"]
            if node in reported:
                raise ValueError("Consumer report contains a duplicate test")
            seen.add(node)
            reported.add(node)
            if case.find("failure") is not None or case.find("error") is not None:
                raise ValueError("Consumer report contains a failed test")
            if case.find("skipped") is None:
                elapsed = float(case.attrib["time"])
                if not 0 <= elapsed < float("inf"):
                    raise ValueError("Consumer test duration is invalid")
                observed[node] = elapsed
        if seen != expected:
            raise ValueError("Consumer report differs from its assignment")
    if plan is None or len(shards) != len(plan["assignments"]):
        raise ValueError("Consumer shard reports are incomplete")
    if reported != set(plan["nodes"]) or len(reported) != len(plan["nodes"]):
        raise ValueError("Consumer report population differs from its plan")
    return observed


def cost_hints(runs: list[dict[str, float]]) -> dict[str, int]:
    """Round mean times for tests observed taking at least three seconds."""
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


def main() -> None:
    """Print advisory weights from downloaded formal-consumer artifacts."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+", type=Path)
    args = parser.parse_args()
    print(json.dumps(cost_hints([read_run(path) for path in args.runs]), indent=2))


if __name__ == "__main__":
    main()
