"""Emit a complete successful pytest collection for consumer-shard planning."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest


class _Collection:
    def __init__(self, destination: Path) -> None:
        self.destination = destination
        self.nodes: tuple[str, ...] | None = None
        self.failed = False

    def pytest_collectreport(self, report: pytest.CollectReport) -> None:
        if report.failed:
            self.failed = True

    def pytest_collection_finish(self, session: pytest.Session) -> None:
        nodes = tuple(item.nodeid for item in session.items)
        if not nodes or len(set(nodes)) != len(nodes):
            self.failed = True
        self.nodes = nodes

    @pytest.hookimpl(trylast=True)
    def pytest_sessionfinish(self, session: pytest.Session, exitstatus: int) -> None:
        if (
            self.failed
            or self.nodes is None
            or exitstatus != 0
            or session.exitstatus != 0
        ):
            return
        payload = {
            "schema_version": "formal-consumer-collection.v1",
            "nodes": self.nodes,
        }
        try:
            with self.destination.open("x", encoding="utf-8") as stream:
                json.dump(payload, stream, sort_keys=True)
                stream.write("\n")
        except OSError:
            session.exitstatus = pytest.ExitCode.TESTS_FAILED


def pytest_configure(config: pytest.Config) -> None:
    """Only collect into a new absolute output chosen by the local orchestrator."""
    target = os.environ.get("BIJUX_FORMAL_COLLECTION_PATH")
    if (
        not config.option.collectonly
        or hasattr(config, "workerinput")
        or getattr(config.option, "numprocesses", None)
        or not target
        or not Path(target).is_absolute()
    ):
        raise pytest.UsageError(
            "Formal collection requires collect-only and an absolute output"
        )
    destination = Path(target)
    if (
        destination.is_symlink()
        or not destination.parent.is_dir()
        or destination.parent.resolve() != destination.parent
    ):
        raise pytest.UsageError(
            "Formal collection output must have an existing physical parent"
        )
    config.pluginmanager.register(
        _Collection(destination), "formal-consumer-collection"
    )
