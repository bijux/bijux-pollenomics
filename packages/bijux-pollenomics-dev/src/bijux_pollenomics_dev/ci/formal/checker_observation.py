"""Observe direct checker launch attempts during named scientific tests.

This is Python-process evidence, not proof of process completion, checker input,
output use, thread attribution, or launches made by descendants. It is not an
adversarial security boundary. The tests retain their own checks.
"""

from __future__ import annotations

from collections.abc import Generator, Mapping
import os
import sys
from typing import Any

import pytest

from .gate import CHECKERS


class CheckerLaunchObserver:
    """Associate direct Python subprocess launch attempts with one test call."""

    def __init__(self, expected: Mapping[str, str | tuple[str, ...]]) -> None:
        """Bind test node IDs to their distinct expected executable paths."""
        self.expected = {
            node: (paths,) if isinstance(paths, str) else paths
            for node, paths in expected.items()
        }
        if any(
            not paths or len(paths) != len(set(paths))
            for paths in self.expected.values()
        ):
            raise ValueError("Checker executable ownership is empty or duplicate")
        self.active: str | None = None
        self.observed: set[str] = set()
        self.visited: set[str] = set()
        self.duplicates: set[str] = set()

    def start(self, nodeid: str) -> None:
        """Begin attribution for one serial test call."""
        if self.active is not None:
            raise ValueError("Overlapping checker test calls are unsupported")
        if nodeid in self.expected:
            if nodeid in self.visited:
                self.duplicates.add(nodeid)
            self.visited.add(nodeid)
        self.active = nodeid
        self.observed.clear()

    def audit(self, event: str, args: tuple[object, ...]) -> None:
        """Record an exact-path direct launch attempt during the active call."""
        if event != "subprocess.Popen" or self.active not in self.expected or not args:
            return
        executable = args[0]
        if isinstance(executable, (str, bytes, os.PathLike)):
            path = os.fsdecode(executable)
            if path in self.expected[self.active]:
                self.observed.add(path)

    def finish(self, nodeid: str) -> None:
        """Refuse a required call without its assigned launch attempt."""
        if self.active != nodeid:
            raise ValueError("Checker test attribution changed")
        missing = (
            nodeid in self.expected and set(self.expected[nodeid]) != self.observed
        )
        self.active = None
        self.observed.clear()
        if missing:
            raise ValueError(f"Required checker was not launched by {nodeid}")

    @pytest.hookimpl(hookwrapper=True)
    def pytest_runtest_call(self, item: pytest.Item) -> Generator[None, Any, None]:
        """Apply launch attribution to pytest's call phase."""
        self.start(item.nodeid)
        outcome = yield
        try:
            self.finish(item.nodeid)
        except ValueError as error:
            if outcome.excinfo is None:
                outcome.force_exception(AssertionError(str(error)))

    def pytest_sessionfinish(self, session: pytest.Session) -> None:
        """Fail the session when required calls are missing or duplicated."""
        missing = set(self.expected) - self.visited
        if missing or self.duplicates:
            reporter = session.config.pluginmanager.get_plugin("terminalreporter")
            if reporter is not None:
                reporter.write_line(
                    f"Checker observations missing={sorted(missing)} "
                    f"duplicates={sorted(self.duplicates)}"
                )
            session.exitstatus = pytest.ExitCode.TESTS_FAILED


def pytest_configure(config: pytest.Config) -> None:
    """Install observation only in the formal consumer process."""
    if hasattr(config, "workerinput") or getattr(config.option, "numprocesses", None):
        raise pytest.UsageError("Formal checker observation requires serial pytest")
    expected: dict[str, tuple[str, ...]] = {}
    for checker in CHECKERS:
        executable = os.environ.get(checker.env)
        if not executable or not os.path.isabs(executable):
            raise pytest.UsageError(f"Missing absolute checker path: {checker.env}")
        for module, name in checker.tests:
            nodeid = f"{module.replace('.', '/')}.py::{name}"
            paths = expected.get(nodeid, ())
            if executable in paths:
                raise pytest.UsageError(f"Duplicate checker ownership: {nodeid}")
            expected[nodeid] = (*paths, executable)
    observer = CheckerLaunchObserver(expected)
    sys.addaudithook(observer.audit)
    config.pluginmanager.register(observer, "formal-checker-launch-observer")
