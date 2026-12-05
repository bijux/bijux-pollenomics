"""Partition selected tests and record phase outcomes from trusted pytest hooks.

Tests ignored before collection are outside the observed universe. Other plugins
and the process writing the receipt are trusted; this is not adversarial proof.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field
import json
import os
from pathlib import Path

import pytest

from . import shard_for


@dataclass
class ShardState:
    """Retain collection and execution identities for the final receipt."""

    universe: list[str]
    selected: list[str]
    completed: set[str] = field(default_factory=set)
    outcomes: dict[str, list[dict[str, str | None]]] = field(default_factory=dict)


_STATE = pytest.StashKey[ShardState]()
_COLLECTION_ISSUES = pytest.StashKey[list[dict[str, str]]]()


def pytest_configure(config: pytest.Config) -> None:
    """Retain collection refusals before the selected universe exists."""
    _require_native_subtest_reports()
    config.stash[_COLLECTION_ISSUES] = []
    config.pluginmanager.register(_PhaseRecorder(config), "bijux-shard-phase-recorder")


def _require_native_subtest_reports() -> None:
    if not isinstance(getattr(pytest, "SubtestReport", None), type):
        raise pytest.UsageError(
            "test shard outcome receipts require pytest 9 native subtest reports"
        )


def pytest_addoption(parser: pytest.Parser) -> None:
    """Expose explicit partition and artifact options."""
    group = parser.getgroup("bijux test partitions")
    group.addoption("--bijux-shard-index", type=int, default=0)
    group.addoption("--bijux-shard-count", type=int, default=1)
    group.addoption("--bijux-shard-receipt", type=Path, default=None)


@pytest.hookimpl(trylast=True)
def pytest_collection_modifyitems(
    config: pytest.Config, items: list[pytest.Item]
) -> None:
    """Shard only after pytest has applied the existing selection contract."""
    count = config.getoption("bijux_shard_count")
    index = config.getoption("bijux_shard_index")
    if count < 1 or not 0 <= index < count:
        raise pytest.UsageError("shard index must be within the positive shard count")
    universe = sorted(item.nodeid for item in items)
    if len(universe) != len(set(universe)):
        raise pytest.UsageError("test collection contains duplicate node IDs")
    selected = [item for item in items if shard_for(item.nodeid, count) == index]
    deselected = [item for item in items if shard_for(item.nodeid, count) != index]
    config.stash[_STATE] = ShardState(
        universe, sorted(item.nodeid for item in selected)
    )
    if deselected:
        config.hook.pytest_deselected(items=deselected)
    items[:] = selected


class _PhaseRecorder:
    """Record reports after regular logreport handlers have seen them."""

    def __init__(self, config: pytest.Config) -> None:
        self.config = config

    @pytest.hookimpl(hookwrapper=True, tryfirst=True)
    def pytest_collectreport(self, report: pytest.CollectReport) -> Iterator[None]:
        """Keep failed or skipped collectors outside the selected node universe."""
        yield
        if report.failed or report.skipped:
            self.config.stash[_COLLECTION_ISSUES].append(
                {
                    "nodeid": report.nodeid,
                    "outcome": report.outcome,
                    "reason": str(report.longrepr)[:2048],
                }
            )

    @pytest.hookimpl(hookwrapper=True, tryfirst=True)
    def pytest_runtest_logreport(self, report: pytest.TestReport) -> Iterator[None]:
        yield
        reason: str | None = None
        xfail = getattr(report, "wasxfail", None)
        if xfail is not None:
            reason = str(xfail)[:2048]
        elif report.skipped and isinstance(report.longrepr, tuple):
            reason = str(report.longrepr[2])[:2048]
        elif report.failed:
            crash = getattr(report.longrepr, "reprcrash", None)
            reason = (
                report.longrepr
                if isinstance(report.longrepr, str)
                else str(getattr(crash, "message", "test phase failed"))
            )[:2048]
        self.config.stash[_STATE].outcomes.setdefault(report.nodeid, []).append(
            {
                "kind": "subtest"
                if isinstance(report, getattr(pytest, "SubtestReport", ()))
                else "test",
                "phase": report.when,
                "outcome": report.outcome,
                "reason": reason,
                "xfail": str(xfail)[:2048] if xfail is not None else None,
            }
        )


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_protocol(
    item: pytest.Item, nextitem: pytest.Item | None
) -> Iterator[None]:
    """Mark a test complete only after its entire pytest protocol returns."""
    yield
    item.config.stash[_STATE].completed.add(item.nodeid)


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    """Write a compact receipt; do not upload temporary fixture trees."""
    config = session.config
    destination = config.getoption("bijux_shard_receipt")
    if destination is None:
        return
    destination = Path(destination).resolve()
    try:
        destination.relative_to(Path(config.rootpath).resolve() / "artifacts")
    except ValueError as error:
        raise pytest.UsageError(
            "shard receipts must be beneath repository artifacts"
        ) from error
    state = config.stash.get(_STATE, ShardState([], []))
    collection_issues: list[dict[str, str]] = config.stash[_COLLECTION_ISSUES]
    payload = {
        "schema_version": "pytest-shard-receipt.v2",
        "revision": os.environ.get("GITHUB_SHA", "local-unattested"),
        "index": config.getoption("bijux_shard_index"),
        "count": config.getoption("bijux_shard_count"),
        "exit_code": int(exitstatus),
        "collection_only": bool(config.option.collectonly),
        "universe": state.universe,
        "selected": state.selected,
        "completed": sorted(state.completed),
        "outcomes": [
            {"nodeid": node, "phases": state.outcomes[node]}
            for node in sorted(state.outcomes)
        ],
        "collection_issues": sorted(
            collection_issues,
            key=lambda issue: (issue["nodeid"], issue["outcome"], issue["reason"]),
        ),
    }
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
