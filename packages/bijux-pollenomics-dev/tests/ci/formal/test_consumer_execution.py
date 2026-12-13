"""Exercise opt-in shard orchestration without running the formal gate."""

from __future__ import annotations

import os
from pathlib import Path
import signal
import subprocess
import sys
from unittest.mock import MagicMock

import pytest

from bijux_pollenomics_dev.ci.formal import consumer_execution as subject
from bijux_pollenomics_dev.ci.formal import gate
from bijux_pollenomics_dev.ci.formal.consumer_shards import parse_plan

HEAD = "a" * 40
RECEIPT = "b" * 64


def test_original_consumer_selection_options_are_preserved() -> None:
    selected, options = subject._arguments()
    assert "-c" in options and "configs/pytest.ini" in options
    assert "no:cacheprovider" in options
    assert selected[-2:] == (
        "packages/bijux-pollenomics-dev/tests/ci/formal/test_gate_owner.py",
        "packages/bijux-pollenomics-dev/tests/ci/formal/test_toolchain_identity.py",
    )
    assert len(selected) == len(set(selected))


def test_unknown_consumer_option_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gate, "CONSUMER_ARGS", (*gate.CONSUMER_ARGS, "-k", "only_one"))
    with pytest.raises(ValueError, match="options changed"):
        subject._arguments()


def test_failed_process_stops_and_waits_for_sibling() -> None:
    bad = subprocess.Popen(
        [sys.executable, "-c", "raise SystemExit(1)"], start_new_session=True
    )
    sibling = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(30)"], start_new_session=True
    )
    try:
        with pytest.raises(ValueError, match="worker failed"):
            subject._wait([bad, sibling])
        assert bad.poll() is not None and sibling.poll() is not None
    finally:
        subject._stop([bad, sibling])


def test_receipt_is_rechecked_when_worker_execution_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    receipt = tmp_path / ".formal-gate-audits.json"
    receipt.write_bytes(b"audited")
    seen: list[Path] = []
    monkeypatch.setattr(subject, "_checkout_head", lambda: HEAD)
    monkeypatch.setattr(gate, "prepare_consumer_environment", lambda _build: {})
    monkeypatch.setattr(
        gate, "validate_audit_receipt", lambda _formal, build: seen.append(build)
    )

    def fail(*_args: object) -> None:
        raise ValueError("worker failed")

    monkeypatch.setattr(subject, "_execute_workers", fail)
    with pytest.raises(ValueError, match="worker failed"):
        subject.run_sharded_consumers(tmp_path)
    assert seen == [tmp_path, tmp_path]


def test_receipt_change_refuses_even_after_worker_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    receipt = tmp_path / ".formal-gate-audits.json"
    receipt.write_bytes(b"audited")
    monkeypatch.setattr(subject, "_checkout_head", lambda: HEAD)
    monkeypatch.setattr(gate, "prepare_consumer_environment", lambda _build: {})
    monkeypatch.setattr(gate, "validate_audit_receipt", lambda *_args: None)

    def change(*_args: object) -> None:
        receipt.write_bytes(b"changed")
        raise ValueError("worker failed")

    monkeypatch.setattr(subject, "_execute_workers", change)
    with pytest.raises(ValueError, match="receipt changed"):
        subject.run_sharded_consumers(tmp_path)


@pytest.mark.parametrize("launch_checker", [True, False])
def test_real_two_worker_execution_with_primary_checker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, launch_checker: bool
) -> None:
    test_root = tmp_path / "tests"
    test_root.mkdir()
    source = test_root / "test_sample.py"
    call = (
        "subprocess.run([os.environ['BIJUX_FIXTURE_CHECKER'], '-c', 'pass'], check=True)"
        if launch_checker
        else "pass"
    )
    source.write_text(
        "import os, subprocess\n"
        "def test_checker():\n"
        f"    {call}\n"
        "def test_other(): assert True\n"
    )
    binary = str(Path(sys.executable).resolve())
    monkeypatch.setattr(
        gate,
        "CHECKERS",
        (
            gate.Checker(
                "fixture",
                "fixture",
                "BIJUX_FIXTURE_CHECKER",
                (("tests.test_sample", "test_checker"),),
            ),
        ),
    )
    monkeypatch.setattr(
        gate,
        "REQUIRED_CONSUMER_TESTS",
        (("tests.test_sample", "test_checker"), ("tests.test_sample", "test_other")),
    )
    monkeypatch.setattr(gate, "ROOT", tmp_path)
    monkeypatch.setattr(
        subject,
        "_arguments",
        lambda: (
            ("tests/test_sample.py",),
            ("-c", "/dev/null", "-q", "-p", "no:cacheprovider"),
        ),
    )
    launcher = tmp_path / "launch.py"
    launcher.write_text(
        "import sys, pytest\n"
        "from bijux_pollenomics_dev.ci.formal import gate\n"
        "gate.CHECKERS = (gate.Checker('fixture', 'fixture', 'BIJUX_FIXTURE_CHECKER', "
        "(('tests.test_sample', 'test_checker'),)),)\n"
        "gate.REQUIRED_CONSUMER_TESTS = (('tests.test_sample', 'test_checker'), ('tests.test_sample', 'test_other'))\n"
        "raise SystemExit(pytest.main(sys.argv[1:]))\n"
    )
    monkeypatch.setattr(
        subject, "_python_pytest", lambda: [sys.executable, str(launcher)]
    )
    env = dict(os.environ, BIJUX_FIXTURE_CHECKER=binary)
    build = tmp_path / "build"
    build.mkdir()
    if not launch_checker:
        with pytest.raises(ValueError, match="worker failed"):
            subject._execute_workers(build, env, HEAD, RECEIPT)
        return
    subject._execute_workers(build, env, HEAD, RECEIPT)
    results = list(build.glob("consumer-shards-*"))
    assert len(results) == 1
    plan = parse_plan((results[0] / "plan.json").read_bytes())
    assert plan.nodes == (
        "tests/test_sample.py::test_checker",
        "tests/test_sample.py::test_other",
    )
    assert all(
        (results[0] / f"worker-{index}/observation.json").is_file()
        for index in range(2)
    )


def test_stop_signals_groups_even_if_leader_has_already_exited(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    process = MagicMock(spec=subprocess.Popen)
    process.pid = 43210
    sent: list[tuple[int, int]] = []
    monkeypatch.setattr(os, "killpg", lambda pid, sig: sent.append((pid, sig)))
    subject._stop([process])
    assert sent == [(43210, signal.SIGTERM), (43210, signal.SIGKILL)]
    assert process.wait.call_count == 2


def test_checkout_identity_checks_actual_git_state(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def git(*args: str) -> str:
        return subprocess.run(
            ["git", *args], cwd=tmp_path, capture_output=True, text=True, check=True
        ).stdout.strip()

    git("init", "-q")
    (tmp_path / "tracked.txt").write_text("initial")
    git("add", "tracked.txt")
    git(
        "-c",
        "user.name=Fixture",
        "-c",
        "user.email=fixture@example.invalid",
        "commit",
        "-qm",
        "fixture",
    )
    monkeypatch.setattr(gate, "ROOT", tmp_path)
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    head = git("rev-parse", "HEAD")
    assert subject._checkout_head() == head
    monkeypatch.setenv("GITHUB_SHA", "0" * 40)
    with pytest.raises(ValueError, match="dirty or differs"):
        subject._checkout_head()
    monkeypatch.delenv("GITHUB_SHA")
    (tmp_path / "tracked.txt").write_text("changed")
    with pytest.raises(ValueError, match="dirty or differs"):
        subject._checkout_head()
    git("checkout", "--", "tracked.txt")
    (tmp_path / "untracked.txt").write_text("untracked")
    with pytest.raises(ValueError, match="dirty or differs"):
        subject._checkout_head()


def test_worker_deadline_stops_process_group() -> None:
    sleeper = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(30)"],
        start_new_session=True,
    )
    try:
        with pytest.raises(TimeoutError, match="deadline"):
            subject._wait([sleeper], timeout_seconds=0.05)
        assert sleeper.poll() is not None
    finally:
        subject._stop([sleeper])


def test_interrupt_waits_for_started_process_groups(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    process = MagicMock(spec=subprocess.Popen)
    process.pid = 43211
    process.poll.side_effect = KeyboardInterrupt
    sent: list[tuple[int, int]] = []
    monkeypatch.setattr(os, "killpg", lambda pid, sig: sent.append((pid, sig)))
    with pytest.raises(KeyboardInterrupt):
        subject._wait([process])
    assert sent == [(43211, signal.SIGTERM), (43211, signal.SIGKILL)]
    assert process.wait.call_count == 2


def test_failed_collection_starts_no_workers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "test_broken.py").write_text("raise ValueError('collection failure')\n")
    monkeypatch.setattr(gate, "ROOT", tmp_path)
    monkeypatch.setattr(
        subject,
        "_arguments",
        lambda: (
            ("test_broken.py",),
            ("-c", "/dev/null", "-q", "-p", "no:cacheprovider"),
        ),
    )
    monkeypatch.setattr(
        subject, "_python_pytest", lambda: [sys.executable, "-m", "pytest"]
    )
    build = tmp_path / "build"
    build.mkdir()
    with pytest.raises(ValueError, match="worker failed"):
        subject._execute_workers(build, dict(os.environ), HEAD, RECEIPT)
    roots = list(build.glob("consumer-shards-*"))
    assert len(roots) == 1
    assert not (roots[0] / "collection.json").exists()
    assert not list(roots[0].glob("worker-*"))


def test_sharded_stage_is_explicit_and_does_not_run_serial_consumer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    called: list[Path] = []
    monkeypatch.setattr(gate, "_owned_root", lambda path: path)
    monkeypatch.setattr(
        subject, "run_sharded_consumers", lambda path: called.append(path)
    )
    monkeypatch.setattr(
        gate, "run_consumers", lambda _: pytest.fail("serial stage was invoked")
    )
    monkeypatch.setattr(
        sys, "argv", ["formal-gate", "consumers-sharded", "--build-root", str(tmp_path)]
    )
    gate.main()
    assert called == [tmp_path]
