"""Observe checker launches in one explicitly assigned serial pytest process.

This records direct Python launch attempts only; it is not an adversarial
security boundary and does not establish checker completion or output use.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys

import pytest

from . import gate
from .checker_observation import CheckerLaunchObserver
from .consumer_shards import (
    RETAINED_PLACEMENT,
    ConsumerPlan,
    parse_plan,
    resolve_registry_node,
)


class _Observed(CheckerLaunchObserver):
    def __init__(self, expected: dict[str, tuple[str, ...]]) -> None:
        super().__init__(expected)
        self.completed: list[tuple[str, str]] = []

    def finish(self, nodeid: str) -> None:
        super().finish(nodeid)
        if nodeid in self.expected:
            self.completed.extend((nodeid, path) for path in self.expected[nodeid])


class _ShardOutput:
    def __init__(
        self, plan: ConsumerPlan, shard: int, destination: Path, observer: _Observed
    ) -> None:
        self.plan = plan
        self.shard = shard
        self.destination = destination
        self.observer = observer
        self.collection_matches = False

    def pytest_collection_finish(self, session: pytest.Session) -> None:
        self.collection_matches = (
            tuple(item.nodeid for item in session.items)
            == self.plan.assignments[self.shard]
        )
        if not self.collection_matches:
            raise pytest.UsageError(
                "Consumer shard collection differs from its assignment"
            )

    @pytest.hookimpl(trylast=True)
    def pytest_sessionfinish(self, session: pytest.Session, exitstatus: int) -> None:
        if exitstatus != 0 or session.exitstatus != 0 or not self.collection_matches:
            return
        expected = tuple(
            pair
            for pair in self.plan.checkers
            if pair[0] in self.plan.assignments[self.shard]
        )
        if len(self.observer.completed) != len(expected) or set(
            self.observer.completed
        ) != set(expected):
            session.exitstatus = pytest.ExitCode.TESTS_FAILED
            return
        payload = {
            "schema_version": (
                "formal-consumer-observation.v1"
                if self.plan.placement == RETAINED_PLACEMENT
                else "formal-consumer-observation.v2"
            ),
            "plan_digest": self.plan.digest,
            "head": self.plan.head,
            "receipt_sha256": self.plan.receipt_sha256,
            "shard": self.shard,
            "observed": self.observer.completed,
        }
        try:
            with self.destination.open("x", encoding="utf-8") as stream:
                json.dump(payload, stream, sort_keys=True)
                stream.write("\n")
        except OSError:
            session.exitstatus = pytest.ExitCode.TESTS_FAILED


def pytest_configure(config: pytest.Config) -> None:
    """Bind a shard to the current gate checker registry and exact node set."""
    if hasattr(config, "workerinput") or getattr(config.option, "numprocesses", None):
        raise pytest.UsageError("Formal checker observation requires serial pytest")
    plan_name = os.environ.get("BIJUX_FORMAL_SHARD_PLAN", "")
    index = os.environ.get("BIJUX_FORMAL_SHARD_INDEX", "")
    output_name = os.environ.get("BIJUX_FORMAL_OBSERVATION_PATH", "")
    if (
        not Path(plan_name).is_absolute()
        or not index.isascii()
        or not index.isdecimal()
        or not Path(output_name).is_absolute()
    ):
        raise pytest.UsageError("Consumer shard plan, index and output are required")
    destination = Path(output_name)
    if (
        destination.is_symlink()
        or not destination.parent.is_dir()
        or destination.parent.resolve() != destination.parent
    ):
        raise pytest.UsageError(
            "Consumer observation output requires a physical parent"
        )
    try:
        plan = parse_plan(Path(plan_name).read_bytes())
    except (OSError, ValueError) as error:
        raise pytest.UsageError("Consumer shard plan is invalid") from error
    shard = int(index)
    if shard >= len(plan.assignments):
        raise pytest.UsageError("Consumer shard index is invalid")
    registry: list[tuple[str, str]] = []
    for checker in gate.CHECKERS:
        executable = os.environ.get(checker.env, "")
        if not os.path.isabs(executable):
            raise pytest.UsageError(f"Missing absolute checker path: {checker.env}")
        try:
            registry.extend(
                (resolve_registry_node(plan.nodes, module, name), executable)
                for module, name in checker.tests
            )
        except ValueError as error:
            raise pytest.UsageError("Checker test is absent or ambiguous") from error
    try:
        required = tuple(
            resolve_registry_node(plan.nodes, module, name)
            for module, name in gate.REQUIRED_CONSUMER_TESTS
        )
    except ValueError as error:
        raise pytest.UsageError("Required test is absent or ambiguous") from error
    if tuple(registry) != plan.checkers or required != plan.required:
        raise pytest.UsageError("Consumer shard plan differs from the gate registry")
    expected: dict[str, tuple[str, ...]] = {}
    for node, executable in registry:
        if node in plan.assignments[shard]:
            expected[node] = (*expected.get(node, ()), executable)
    observer = _Observed(expected)
    sys.addaudithook(observer.audit)
    config.pluginmanager.register(observer, "formal-checker-launch-observer")
    config.pluginmanager.register(
        _ShardOutput(plan, shard, destination, observer), "formal-consumer-shard-output"
    )
