"""Observe a historical test's direct checker launch in its own interpreter."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Any

import pytest


class Observer:
    """Bind one test call to the exact checker supplied by the parent gate."""

    def __init__(self, test: str, checker: str, receipt: Path) -> None:
        """Bind the expected test, checker and observation destination."""
        self.test = test
        self.checker = checker
        self.receipt = receipt
        self.active = False
        self.visits = 0
        self.attempts = 0
        self.started = False

    def audit(self, event: str, args: tuple[object, ...]) -> None:
        """Record attempts to start the expected checker during the test."""
        if event != "subprocess.Popen" or not self.active or not args:
            return
        executable = args[0]
        if (
            isinstance(executable, (str, bytes, os.PathLike))
            and os.fsdecode(executable) == self.checker
        ):
            self.attempts += 1

    @pytest.hookimpl(hookwrapper=True)
    def pytest_runtest_call(self, item: pytest.Item) -> Any:
        """Require an observed checker process during the selected test."""
        if item.name != self.test or self.active:
            raise ValueError("Historical checker test identity differs")
        self.visits += 1
        self.active = True
        outcome = yield
        self.active = False
        if not self.started and outcome.excinfo is None:
            outcome.force_exception(
                AssertionError("Historical checker was not launched")
            )

    def pytest_sessionfinish(self, session: pytest.Session) -> None:
        """Write a receipt only for one successful, observed test."""
        if (
            self.visits != 1
            or not self.started
            or session.exitstatus != pytest.ExitCode.OK
        ):
            session.exitstatus = pytest.ExitCode.TESTS_FAILED
            return
        data = {
            "test": self.test,
            "checker": self.checker,
            "direct_process_started": True,
        }
        with self.receipt.open("x", encoding="utf-8") as output:
            json.dump(data, output, sort_keys=True)


def pytest_configure(config: pytest.Config) -> None:
    """Install the observer before the historical test is imported."""
    test = os.environ["BIJUX_HISTORICAL_CHECKER_TEST"]
    checker = os.environ["BIJUX_LRA_JOINT_AGE_SCENARIO_CHECKER"]
    receipt = Path(os.environ["BIJUX_HISTORICAL_CHECKER_RECEIPT"])
    if not os.path.isabs(checker) or receipt.exists() or receipt.is_symlink():
        raise pytest.UsageError("Historical checker or observation path is invalid")
    observer = Observer(test, checker, receipt)
    sys.addaudithook(observer.audit)

    class ObservedPopen(subprocess.Popen[Any]):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            before = observer.attempts
            super().__init__(*args, **kwargs)
            if observer.active and observer.attempts > before and self.pid > 0:
                observer.started = True

    subprocess.Popen = ObservedPopen  # type: ignore[misc]
    config.pluginmanager.register(observer, "historical-checker-observer")
