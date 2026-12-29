"""Exercise opt-in shard orchestration without running the formal gate."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
import yaml

from bijux_pollenomics_dev.ci.formal import consumer_execution as subject
from bijux_pollenomics_dev.ci.formal import gate
from bijux_pollenomics_dev.ci.formal.consumer_shards import (
    MAX_EXPERIMENTAL_WORKERS,
    parse_plan,
)

HEAD = "a" * 40
RECEIPT = "b" * 64


def test_failure_diagnostics_are_bounded_and_tolerate_missing_logs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    log = tmp_path / "pytest.log"
    log.write_bytes(b"old-marker" + b"x" * 17000 + b"failure-marker\xff")
    subject._report_logs((log, tmp_path / "missing.log"))
    output = capsys.readouterr().out
    assert "old-marker" not in output
    assert "failure-marker\ufffd" in output
    assert "Cannot read formal consumer log missing.log" in output
    assert len(output) < 17000


def test_audited_comparison_is_explicitly_dispatched() -> None:
    workflow = gate.ROOT / ".github/workflows/formal-consumer-shard-qualification.yml"
    config = yaml.load(workflow.read_text(), Loader=yaml.BaseLoader)
    options = config["on"]["workflow_dispatch"]["inputs"]["audited_comparison"]
    assert options["type"] == "boolean" and options["default"] == "false"
    comparison = config["jobs"]["audited-comparison"]
    qualification_if = config["jobs"]["consumer-shard-qualification"]["if"]
    admission = qualification_if.removeprefix("${{").removesuffix("}}").strip()
    assert comparison["if"] == (
        "${{ ("
        + admission
        + ") && (github.event_name == 'workflow_dispatch' && inputs.audited_comparison) }}"
    )
    assert comparison["needs"] == "consumer-shard-qualification"


def test_comparison_supports_both_orders_without_repeating_a_consumer() -> None:
    workflow = gate.ROOT / ".github/workflows/formal-consumer-shard-qualification.yml"
    config = yaml.load(workflow.read_text(), Loader=yaml.BaseLoader)
    ordering = config["on"]["workflow_dispatch"]["inputs"]["sharded_first"]
    assert ordering["type"] == "boolean" and ordering["default"] == "false"
    workers = config["on"]["workflow_dispatch"]["inputs"]["worker_count"]
    assert workers["type"] == "choice" and workers["default"] == "2"
    assert workers["options"] == [
        str(count) for count in range(2, MAX_EXPERIMENTAL_WORKERS + 1)
    ]
    steps = config["jobs"]["audited-comparison"]["steps"]
    selected = [step for step in steps if "gate consumers" in step.get("run", "")]
    for first in (False, True):
        condition = (
            "${{ inputs.sharded_first }}" if first else "${{ !inputs.sharded_first }}"
        )
        active = [step for step in selected if step.get("if") == condition]
        stages = [step["run"].split("gate ", 1)[1].split()[0] for step in active]
        assert stages == (
            ["consumers-sharded", "consumers"]
            if first
            else ["consumers", "consumers-sharded"]
        )
    assert len(selected) == 4
    for stage in ("consumers", "consumers-sharded"):
        variants = [
            {key: value for key, value in step.items() if key not in {"name", "if"}}
            for step in selected
            if step["run"].split("gate ", 1)[1].split()[0] == stage
        ]
        assert len(variants) == 2 and variants[0] == variants[1]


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


@pytest.mark.skipif(
    sys.platform != "linux" or not hasattr(os, "waitid"),
    reason="Linux nonreaping waitid unavailable",
)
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
        if bad.poll() is None or sibling.poll() is None:
            subject._stop([bad, sibling])


def test_receipt_is_rechecked_when_worker_execution_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    receipt = tmp_path / ".formal-gate-audits.json"
    receipt.write_bytes(b"audited")
    seen: list[Path] = []
    environments: list[Path] = []
    monkeypatch.setattr(subject, "_require_nonreaping_wait", lambda: None)
    monkeypatch.setattr(subject, "_checkout_head", lambda: HEAD)

    def prepare(_build: Path, *, environment_root: Path) -> dict[str, str]:
        environments.append(environment_root)
        return {}

    monkeypatch.setattr(gate, "prepare_consumer_environment", prepare)
    monkeypatch.setattr(
        gate, "validate_audit_receipt", lambda _formal, build: seen.append(build)
    )

    def fail(*_args: object) -> None:
        raise ValueError("worker failed")

    monkeypatch.setattr(subject, "_execute_workers", fail)
    with pytest.raises(ValueError, match="worker failed"):
        subject.run_sharded_consumers(tmp_path)
    assert seen == [tmp_path, tmp_path]
    assert environments == [tmp_path / "sharded-consumer-environment"]


def test_distributed_worker_refuses_missing_audit_before_collection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(subject, "_require_nonreaping_wait", lambda: None)
    monkeypatch.setattr(subject, "_checkout_head", lambda: HEAD)

    def refuse(*_args: object) -> None:
        raise ValueError("audit receipt missing")

    monkeypatch.setattr(gate, "validate_audit_receipt", refuse)
    monkeypatch.setattr(
        subject, "_collect_plan", lambda *_args: pytest.fail("collection started")
    )
    with pytest.raises(ValueError, match="audit receipt missing"):
        subject.run_distributed_consumer(tmp_path, shard=0, count=6)


@pytest.mark.parametrize("status,digest", [("passed", "0" * 64), ("running", None)])
def test_copied_invalid_audit_is_refused_by_distributed_consumer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, status: str, digest: str | None
) -> None:
    action = yaml.load(
        (
            gate.ROOT / ".github/actions/formal-consumer-environment/action.yml"
        ).read_text(),
        Loader=yaml.BaseLoader,
    )
    binding = next(
        step["run"]
        for step in action["runs"]["steps"]
        if step.get("name") == "Bind the completed audit to the restored proof"
    )
    proof = tmp_path / "artifacts/lra-input-proof"
    audit = tmp_path / "artifacts/formal-audit-download"
    proof.mkdir(parents=True)
    audit.mkdir(parents=True)
    build = b"verified-build-fixture"
    (proof / ".formal-gate-build.json").write_bytes(build)
    (audit / "build.json").write_bytes(build)
    (audit / "audit.json").write_text(
        json.dumps(
            {
                "status": status,
                "build_receipt": digest or hashlib.sha256(build).hexdigest(),
            }
        )
    )
    subprocess.run(["bash", "-c", binding], cwd=tmp_path, check=True)
    monkeypatch.setattr(subject, "_require_nonreaping_wait", lambda: None)
    monkeypatch.setattr(subject, "_checkout_head", lambda: HEAD)
    # Isolate receipt admission from the separate full Lean build verification.
    monkeypatch.setattr(gate, "validate_build_receipt", lambda *_args: None)
    monkeypatch.setattr(
        gate,
        "prepare_consumer_environment",
        lambda *_args, **_kwargs: pytest.fail("consumer started"),
    )
    with pytest.raises(ValueError, match="audit receipt does not match"):
        subject.run_distributed_consumer(proof, shard=0, count=6)


def test_sharded_environment_has_separate_owned_python_and_cache(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(gate, "validate_checker_ownership", lambda *_args: None)
    monkeypatch.setattr(gate, "validate_audit_receipt", lambda *_args: None)
    monkeypatch.setattr(gate, "CHECKER_ENV", {})
    monkeypatch.setattr(subprocess, "run", lambda *_args, **_kwargs: None)
    serial = gate.prepare_consumer_environment(tmp_path)
    shard_root = tmp_path / "sharded-consumer-environment"
    sharded = gate.prepare_consumer_environment(tmp_path, environment_root=shard_root)
    assert serial["UV_PROJECT_ENVIRONMENT"] == str(tmp_path / "python")
    assert serial["UV_CACHE_DIR"] == str(tmp_path / "uv-cache")
    assert sharded["UV_PROJECT_ENVIRONMENT"] == str(shard_root / "python")
    assert sharded["UV_CACHE_DIR"] == str(shard_root / "uv-cache")
    with pytest.raises(ValueError, match="owned by the build"):
        gate.prepare_consumer_environment(tmp_path, environment_root=tmp_path.parent)
    link = tmp_path / "linked-environment"
    link.symlink_to(shard_root, target_is_directory=True)
    with pytest.raises(ValueError, match="owned by the build"):
        gate.prepare_consumer_environment(tmp_path, environment_root=link)


def test_receipt_change_refuses_even_after_worker_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    receipt = tmp_path / ".formal-gate-audits.json"
    receipt.write_bytes(b"audited")
    monkeypatch.setattr(subject, "_require_nonreaping_wait", lambda: None)
    monkeypatch.setattr(subject, "_checkout_head", lambda: HEAD)
    monkeypatch.setattr(
        gate, "prepare_consumer_environment", lambda _build, **_kwargs: {}
    )
    monkeypatch.setattr(gate, "validate_audit_receipt", lambda *_args: None)

    def change(*_args: object) -> None:
        receipt.write_bytes(b"changed")
        raise ValueError("worker failed")

    monkeypatch.setattr(subject, "_execute_workers", change)
    with pytest.raises(ValueError, match="receipt changed"):
        subject.run_sharded_consumers(tmp_path)


def _exercise_real_worker_execution(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    launch_checker: bool,
    capsys: pytest.CaptureFixture[str],
    worker_count: int,
    *,
    distributed: bool = False,
    reference: bool = False,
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
        + "".join(
            f"def test_extra_{index}(): assert True\n"
            for index in range(worker_count - 2)
        )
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
    if distributed or reference:
        (build / ".formal-gate-build.json").write_bytes(b"rechecked build")
        (build / ".formal-gate-audits.json").write_bytes(b"completed audit")
        monkeypatch.setattr(subject, "_checkout_head", lambda: HEAD)
        monkeypatch.setattr(gate, "validate_checker_ownership", lambda *_args: None)
        monkeypatch.setattr(gate, "validate_audit_receipt", lambda *_args: None)
        monkeypatch.setattr(
            gate, "prepare_consumer_environment", lambda *_args, **_kwargs: env
        )
        if reference:
            monkeypatch.setattr(subject, "_require_full_checkout", lambda: None)
            result = subject.run_reference_plan(build, count=2)
            plan = parse_plan((result / "plan.json").read_bytes())
            assert plan.nodes == (
                "tests/test_sample.py::test_checker",
                "tests/test_sample.py::test_other",
            )
            assert plan.required == plan.nodes
            assert not (result / "worker-0").exists()
            return
        if launch_checker:
            result = subject.run_distributed_consumer(build, shard=0, count=2)
            assert (result / "worker-0/observation.json").is_file()
            assert (result / "worker-0/junit.xml").is_file()
        else:
            with pytest.raises(ValueError, match="worker failed"):
                subject.run_distributed_consumer(build, shard=0, count=2)
        return
    if not launch_checker:
        stopped: list[int] = []
        original_stop = subject._stop

        def stop_once(processes: list[subprocess.Popen[bytes]]) -> None:
            stopped.append(len(processes))
            original_stop(processes)

        monkeypatch.setattr(subject, "_stop", stop_once)
        with pytest.raises(ValueError, match="worker failed"):
            subject._execute_workers(build, env, HEAD, RECEIPT, worker_count)
        assert stopped == [worker_count]
        assert "Formal consumer log worker-" in capsys.readouterr().out
        return
    subject._execute_workers(build, env, HEAD, RECEIPT, worker_count)
    assert "Formal consumer log worker-" in capsys.readouterr().out
    results = list(build.glob("consumer-shards-*"))
    assert len(results) == 1
    plan = parse_plan((results[0] / "plan.json").read_bytes())
    assert plan.nodes == (
        "tests/test_sample.py::test_checker",
        "tests/test_sample.py::test_other",
        *(
            f"tests/test_sample.py::test_extra_{index}"
            for index in range(worker_count - 2)
        ),
    )
    assert all(
        (results[0] / f"worker-{index}/observation.json").is_file()
        for index in range(worker_count)
    )


@pytest.mark.skipif(
    sys.platform != "linux" or not hasattr(os, "waitid"),
    reason="Linux nonreaping waitid unavailable",
)
def test_real_reference_collection_uses_the_worker_plan(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _exercise_real_worker_execution(
        tmp_path, monkeypatch, True, capsys, 2, reference=True
    )


@pytest.mark.skipif(
    sys.platform != "linux" or not hasattr(os, "waitid"),
    reason="Linux nonreaping waitid unavailable",
)
@pytest.mark.parametrize("launch_checker", [True, False])
def test_real_two_worker_execution_with_primary_checker(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    launch_checker: bool,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _exercise_real_worker_execution(tmp_path, monkeypatch, launch_checker, capsys, 2)


@pytest.mark.skipif(
    sys.platform != "linux" or not hasattr(os, "waitid"),
    reason="Linux nonreaping waitid unavailable",
)
@pytest.mark.parametrize("launch_checker", [True, False])
def test_real_distributed_consumer_requires_checker_launch(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    launch_checker: bool,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _exercise_real_worker_execution(
        tmp_path, monkeypatch, launch_checker, capsys, 2, distributed=True
    )


@pytest.mark.skipif(
    sys.platform != "linux" or not hasattr(os, "waitid"),
    reason="Linux nonreaping waitid unavailable",
)
@pytest.mark.parametrize("worker_count", [3, 4])
@pytest.mark.parametrize("launch_checker", [True, False])
def test_real_additional_workers_check_ownership_and_stop_siblings(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    launch_checker: bool,
    worker_count: int,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _exercise_real_worker_execution(
        tmp_path, monkeypatch, launch_checker, capsys, worker_count
    )


def test_stop_never_signals_an_already_reaped_leader(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    process = MagicMock(spec=subprocess.Popen)
    process.pid = 43210
    process.returncode = 1
    sent: list[tuple[int, int]] = []
    monkeypatch.setattr(os, "killpg", lambda pid, sig: sent.append((pid, sig)))
    subject._stop([process])
    assert sent == []
    process.wait.assert_not_called()


def test_stop_terminates_unreaped_group_before_wait(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    process = MagicMock(spec=subprocess.Popen)
    process.pid = 43210
    process.returncode = None
    sent: list[tuple[int, int]] = []
    monkeypatch.setattr(os, "killpg", lambda pid, sig: sent.append((pid, sig)))
    subject._stop([process])
    assert sent == [(43210, signal.SIGTERM), (43210, signal.SIGKILL)]
    process.wait.assert_called_once_with(timeout=5)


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


@pytest.mark.skipif(
    sys.platform != "linux" or not hasattr(os, "waitid"),
    reason="Linux nonreaping waitid unavailable",
)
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
        if sleeper.poll() is None:
            subject._stop([sleeper])


def test_interrupt_waits_for_started_process_groups(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    process = MagicMock(spec=subprocess.Popen)
    process.pid = 43211
    process.returncode = None
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(
        os, "waitid", MagicMock(side_effect=KeyboardInterrupt), raising=False
    )
    sent: list[tuple[int, int]] = []
    monkeypatch.setattr(os, "killpg", lambda pid, sig: sent.append((pid, sig)))
    with pytest.raises(KeyboardInterrupt):
        subject._wait([process])
    assert sent == [(43211, signal.SIGTERM), (43211, signal.SIGKILL)]
    process.wait.assert_called_once_with(timeout=5)


@pytest.mark.skipif(
    sys.platform != "linux" or not hasattr(os, "waitid"),
    reason="Linux nonreaping waitid unavailable",
)
def test_failed_collection_starts_no_workers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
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
    assert "collection failure" in capsys.readouterr().out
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


def test_worker_option_is_bounded_and_only_allowed_for_sharded_stage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    called: list[tuple[Path, int]] = []
    monkeypatch.setattr(gate, "_owned_root", lambda path: path)
    monkeypatch.setattr(
        subject,
        "run_sharded_consumers",
        lambda path, *, worker_count: called.append((path, worker_count)),
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "formal-gate",
            "consumers-sharded",
            "--build-root",
            str(tmp_path),
            "--workers",
            "4",
        ],
    )
    gate.main()
    assert called == [(tmp_path, 4)]
    for arguments in (
        ["consumers", "--workers", "3"],
        ["consumers-sharded", "--workers", "5"],
        ["consumers-sharded", "--workers", "1"],
    ):
        monkeypatch.setattr(sys, "argv", ["formal-gate", *arguments])
        with pytest.raises(SystemExit):
            gate.main()


@pytest.mark.parametrize("count", (True, 0, 1, 5, -1))
def test_invalid_experimental_worker_count_refuses_before_execution(
    tmp_path: Path, count: int
) -> None:
    with pytest.raises(ValueError, match="worker count"):
        subject.run_sharded_consumers(tmp_path, worker_count=count)


def test_second_worker_launch_failure_cleans_started_group_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import json
    from typing import Any

    monkeypatch.setattr(gate, "ROOT", tmp_path)
    monkeypatch.setattr(gate, "CHECKERS", ())
    monkeypatch.setattr(gate, "REQUIRED_CONSUMER_TESTS", ())
    monkeypatch.setattr(subject, "_arguments", lambda: (("test_sample.py",), ()))
    collector = MagicMock(spec=subprocess.Popen)
    collector.pid = 43212
    collector.returncode = None
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(
        os,
        "waitid",
        lambda *_args: SimpleNamespace(si_code=os.CLD_EXITED, si_status=0),
        raising=False,
    )
    worker = MagicMock(spec=subprocess.Popen)
    worker.pid = 43213
    worker.returncode = None
    calls = 0

    def launch(*_args: Any, **kwargs: Any) -> Any:
        nonlocal calls
        calls += 1
        if calls == 1:
            target = Path(kwargs["env"]["BIJUX_FORMAL_COLLECTION_PATH"])
            target.write_text(
                json.dumps(
                    {
                        "schema_version": "formal-consumer-collection.v1",
                        "nodes": ["test_sample.py::test_a", "test_sample.py::test_b"],
                    }
                )
            )
            return collector
        if calls == 2:
            return worker
        raise OSError("second worker could not start")

    monkeypatch.setattr(subprocess, "Popen", launch)
    sent: list[tuple[int, int]] = []
    monkeypatch.setattr(os, "killpg", lambda pid, sig: sent.append((pid, sig)))
    build = tmp_path / "build"
    build.mkdir()
    with pytest.raises(OSError, match="could not start"):
        subject._execute_workers(build, {}, HEAD, RECEIPT)
    assert sent == [(43213, signal.SIGTERM), (43213, signal.SIGKILL)]
    worker.wait.assert_called_once_with(timeout=5)


def test_missing_nonreaping_wait_support_refuses_before_any_worker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delattr(os, "waitid", raising=False)
    monkeypatch.setattr(
        subprocess, "Popen", lambda *_args, **_kwargs: pytest.fail("worker started")
    )
    with pytest.raises(ValueError, match="nonreaping waitid"):
        subject._execute_workers(tmp_path, {}, HEAD, RECEIPT)
    assert not list(tmp_path.iterdir())


def test_non_linux_refuses_even_with_waitid(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(os, "waitid", lambda *_args: None, raising=False)
    monkeypatch.setattr(
        subprocess, "Popen", lambda *_args, **_kwargs: pytest.fail("worker started")
    )
    with pytest.raises(ValueError, match="require Linux"):
        subject._execute_workers(tmp_path, {}, HEAD, RECEIPT)
    assert not list(tmp_path.iterdir())


def test_stop_reports_signal_failure_after_reaping_all(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    process = MagicMock(spec=subprocess.Popen)
    process.pid = 43214
    process.returncode = None
    sent: list[int] = []

    def fail(_pid: int, sig: int) -> None:
        sent.append(sig)
        raise PermissionError("denied")

    monkeypatch.setattr(os, "killpg", fail)
    with pytest.raises(ValueError, match="could not be stopped"):
        subject._stop([process])
    assert sent == [signal.SIGTERM, signal.SIGKILL]
    process.wait.assert_called_once_with(timeout=5)


def test_failure_observation_preserves_leader_ids_until_group_cleanup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    first = MagicMock(spec=subprocess.Popen)
    first.pid = 43215
    first.returncode = None
    second = MagicMock(spec=subprocess.Popen)
    second.pid = 43216
    second.returncode = None
    events: list[tuple[str, int]] = []
    first.wait.side_effect = lambda **_kwargs: events.append(("wait", first.pid))
    second.wait.side_effect = lambda **_kwargs: events.append(("wait", second.pid))
    statuses = iter((SimpleNamespace(si_code=os.CLD_EXITED, si_status=1), None))
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(os, "waitid", lambda *_args: next(statuses), raising=False)
    monkeypatch.setattr(
        os, "killpg", lambda pid, sig: events.append((f"signal-{sig}", pid))
    )
    with pytest.raises(ValueError, match="worker failed"):
        subject._wait([first, second])
    assert events == [
        (f"signal-{signal.SIGTERM}", 43215),
        (f"signal-{signal.SIGTERM}", 43216),
        (f"signal-{signal.SIGKILL}", 43215),
        (f"signal-{signal.SIGKILL}", 43216),
        ("wait", 43215),
        ("wait", 43216),
    ]


def test_external_reap_does_not_signal_reused_group_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    process = MagicMock(spec=subprocess.Popen)
    process.pid = 43217
    process.returncode = None
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(
        os, "waitid", MagicMock(side_effect=ChildProcessError), raising=False
    )
    sent: list[int] = []
    monkeypatch.setattr(os, "killpg", lambda pid, _sig: sent.append(pid))
    with pytest.raises(ValueError, match="reaped externally"):
        subject._wait([process])
    assert process.returncode == 255
    assert sent == []


def test_reference_checkout_rejects_hidden_index_entries(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def git(*args: str) -> None:
        subprocess.run(["git", *args], cwd=tmp_path, capture_output=True, check=True)

    git("init", "-q")
    (tmp_path / "tracked.txt").write_text("source")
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
    subject._require_full_checkout()
    git("update-index", "--skip-worktree", "tracked.txt")
    with pytest.raises(ValueError, match="full visible checkout"):
        subject._require_full_checkout()
    git("update-index", "--no-skip-worktree", "tracked.txt")
    git("update-index", "--assume-unchanged", "tracked.txt")
    with pytest.raises(ValueError, match="full visible checkout"):
        subject._require_full_checkout()


def test_reference_collection_rechecks_receipts_and_never_starts_worker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / ".formal-gate-build.json").write_bytes(b"build")
    (tmp_path / ".formal-gate-audits.json").write_bytes(b"audit")
    checks: list[str] = []
    monkeypatch.setattr(subject, "_require_nonreaping_wait", lambda: None)
    monkeypatch.setattr(
        subject, "_require_full_checkout", lambda: checks.append("full")
    )
    monkeypatch.setattr(subject, "_checkout_head", lambda: HEAD)
    monkeypatch.setattr(
        gate, "validate_audit_receipt", lambda *_: checks.append("audit")
    )
    monkeypatch.setattr(gate, "prepare_consumer_environment", lambda *_a, **_k: {})
    monkeypatch.setattr(
        subject, "_start_worker", lambda *_a: pytest.fail("worker started")
    )

    def collect(root: Path, *_args: object) -> tuple[None, Path]:
        plan = root / "plan.json"
        plan.write_bytes(b"reference")
        return None, plan

    monkeypatch.setattr(subject, "_collect_plan", collect)
    result = subject.run_reference_plan(tmp_path, count=2)
    assert (result / "plan.json").read_bytes() == b"reference"
    assert checks == ["full", "audit", "audit", "full"]
    with pytest.raises(ValueError, match="count"):
        subject.run_reference_plan(tmp_path, count=0)


def test_reference_collection_refuses_changed_audit_receipt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / ".formal-gate-build.json").write_bytes(b"build")
    receipt = tmp_path / ".formal-gate-audits.json"
    receipt.write_bytes(b"audit")
    monkeypatch.setattr(subject, "_require_nonreaping_wait", lambda: None)
    monkeypatch.setattr(subject, "_require_full_checkout", lambda: None)
    monkeypatch.setattr(subject, "_checkout_head", lambda: HEAD)
    monkeypatch.setattr(gate, "validate_audit_receipt", lambda *_: None)
    monkeypatch.setattr(gate, "prepare_consumer_environment", lambda *_a, **_k: {})

    def mutate(root: Path, *_args: object) -> tuple[None, Path]:
        receipt.write_bytes(b"changed")
        return None, root / "plan.json"

    monkeypatch.setattr(subject, "_collect_plan", mutate)
    with pytest.raises(ValueError, match="audit receipt changed"):
        subject.run_reference_plan(tmp_path, count=2)


def test_reference_collection_rechecks_full_checkout_after_collection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / ".formal-gate-build.json").write_bytes(b"build")
    (tmp_path / ".formal-gate-audits.json").write_bytes(b"audit")
    calls: list[bool] = []

    def full_checkout() -> None:
        calls.append(True)
        if len(calls) == 2:
            raise ValueError("checkout became sparse")

    monkeypatch.setattr(subject, "_require_nonreaping_wait", lambda: None)
    monkeypatch.setattr(subject, "_require_full_checkout", full_checkout)
    monkeypatch.setattr(subject, "_checkout_head", lambda: HEAD)
    monkeypatch.setattr(gate, "validate_audit_receipt", lambda *_: None)
    monkeypatch.setattr(gate, "prepare_consumer_environment", lambda *_a, **_k: {})
    monkeypatch.setattr(
        subject, "_collect_plan", lambda root, *_a: (None, root / "plan.json")
    )
    with pytest.raises(ValueError, match="checkout became sparse"):
        subject.run_reference_plan(tmp_path, count=2)
