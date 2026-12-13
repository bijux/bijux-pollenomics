"""Explicit opt-in orchestration of serial formal-consumer processes.

The default formal gate remains serial. This path must not be used as a
replacement for the full gate until its mixed-process behavior and real
scientific inputs have been independently qualified.
"""

from __future__ import annotations

from contextlib import suppress
import hashlib
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import time

from . import gate
from .consumer_shards import (
    build_plan,
    encode_plan,
    parse_collection,
    result_from_observation,
    validate_results,
)


def _nodeid(module: str, name: str) -> str:
    return f"{module.replace('.', '/')}.py::{name}"


def _checkout_head() -> str:
    """Use the actual clean checkout identity rather than a worker claim."""
    head = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=gate.ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    status = subprocess.run(
        ["git", "status", "--porcelain=v1", "--untracked-files=all"],
        cwd=gate.ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    if status or (os.environ.get("GITHUB_SHA") and os.environ["GITHUB_SHA"] != head):
        raise ValueError("Consumer shard checkout is dirty or differs from the CI head")
    return head


def _arguments() -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Refuse an unrecognized selection or pytest option instead of dropping it."""
    selected = tuple(arg for arg in gate.CONSUMER_ARGS if arg.startswith("packages/"))
    options = tuple(
        arg for arg in gate.CONSUMER_ARGS if not arg.startswith("packages/")
    )
    if options != (
        "-c",
        "configs/pytest.ini",
        "-q",
        "-p",
        "no:cacheprovider",
        "-p",
        "bijux_pollenomics_dev.ci.formal.checker_observation",
    ):
        raise ValueError("Formal consumer options changed; review shard routing")
    return selected + (
        "packages/bijux-pollenomics-dev/tests/ci/formal/test_gate_owner.py",
        "packages/bijux-pollenomics-dev/tests/ci/formal/test_toolchain_identity.py",
    ), ("-c", "configs/pytest.ini", "-q", "-p", "no:cacheprovider")


def _python_pytest() -> list[str]:
    return ["uv", "run", "--python", "3.11", "--no-sync", "python", "-m", "pytest"]


def _stop(processes: list[subprocess.Popen[bytes]]) -> None:
    """Stop and wait for all groups, including descendants of exited leaders."""
    for process in processes:
        with suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGTERM)
    for process in processes:
        with suppress(subprocess.TimeoutExpired):
            process.wait(timeout=5)
    # A failed leader may have left children that ignore TERM.
    for process in processes:
        with suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
    for process in processes:
        process.wait()


def _wait(
    processes: list[subprocess.Popen[bytes]], *, timeout_seconds: float = 1200
) -> None:
    """Fail promptly on any worker or deadline and leave no siblings behind."""
    deadline = time.monotonic() + timeout_seconds
    try:
        while True:
            states = [process.poll() for process in processes]
            if any(status is not None and status != 0 for status in states):
                raise ValueError("Formal consumer worker failed")
            if all(status is not None for status in states):
                return
            if time.monotonic() >= deadline:
                raise TimeoutError("Formal consumer worker deadline expired")
            time.sleep(0.1)
    except BaseException:
        _stop(processes)
        raise


def run_sharded_consumers(build: Path) -> None:
    """Collect and run two workers with the same audited proof build.

    The caller must hold the formal gate lock. This explicit path is not used
    by CI or the default serial consumer stage.
    """
    head = _checkout_head()
    env = gate.prepare_consumer_environment(build)
    receipt = gate._receipt_path(build, ".formal-gate-audits.json")
    gate.validate_audit_receipt(gate.ROOT / "formal", build)
    receipt_sha256 = hashlib.sha256(receipt.read_bytes()).hexdigest()
    try:
        _execute_workers(build, env, head, receipt_sha256)
    finally:
        gate.validate_audit_receipt(gate.ROOT / "formal", build)
        if hashlib.sha256(receipt.read_bytes()).hexdigest() != receipt_sha256:
            raise ValueError("Formal audit receipt changed during execution")
        if _checkout_head() != head:
            raise ValueError("Formal consumer checkout changed during execution")


def _execute_workers(
    build: Path, env: dict[str, str], head: str, receipt_sha256: str
) -> None:
    selected, options = _arguments()
    run_root = Path(tempfile.mkdtemp(prefix="consumer-shards-", dir=build))
    print(f"Formal consumer shard evidence: {run_root}", flush=True)
    collection = run_root / "collection.json"
    for name in ("collection-tmp", "collection-cache"):
        (run_root / name).mkdir()
    collect_env = dict(
        env,
        BIJUX_FORMAL_COLLECTION_PATH=str(collection),
        TMPDIR=str(run_root / "collection-tmp"),
        UV_CACHE_DIR=str(run_root / "collection-cache"),
    )
    with (run_root / "collection.log").open("xb") as log:
        collector = subprocess.Popen(
            [
                *_python_pytest(),
                *options,
                "--durations=20",
                "--collect-only",
                "-p",
                "bijux_pollenomics_dev.ci.formal.consumer_collection",
                f"--rootdir={gate.ROOT}",
                f"--basetemp={run_root / 'collection-scratch'}",
                *selected,
            ],
            cwd=gate.ROOT,
            env=collect_env,
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        _wait([collector], timeout_seconds=300)
    nodes = parse_collection(collection.read_bytes())
    required = tuple(
        _nodeid(module, name) for module, name in gate.REQUIRED_CONSUMER_TESTS
    )
    checkers = tuple(
        (_nodeid(module, name), env[checker.env])
        for checker in gate.CHECKERS
        for module, name in checker.tests
    )
    plan = build_plan(
        head=head,
        receipt_sha256=receipt_sha256,
        nodes=nodes,
        required=required,
        checkers=checkers,
        shard_count=2,
    )
    plan_file = run_root / "plan.json"
    with plan_file.open("xb") as stream:
        stream.write(encode_plan(plan))
    processes: list[subprocess.Popen[bytes]] = []
    logs = []
    paths: list[tuple[Path, Path]] = []
    try:
        for shard, assigned in enumerate(plan.assignments):
            worker_root = run_root / f"worker-{shard}"
            worker_root.mkdir()
            for name in ("tmp", "cache"):
                (worker_root / name).mkdir()
            junit = worker_root / "junit.xml"
            observation = worker_root / "observation.json"
            worker_env = dict(
                env,
                BIJUX_FORMAL_SHARD_PLAN=str(plan_file),
                BIJUX_FORMAL_SHARD_INDEX=str(shard),
                BIJUX_FORMAL_OBSERVATION_PATH=str(observation),
                TMPDIR=str(worker_root / "tmp"),
                UV_CACHE_DIR=str(worker_root / "cache"),
            )
            log = (worker_root / "pytest.log").open("xb")
            logs.append(log)
            paths.append((junit, observation))
            processes.append(
                subprocess.Popen(
                    [
                        *_python_pytest(),
                        *options,
                        "--durations=20",
                        "-p",
                        "bijux_pollenomics_dev.ci.formal.consumer_junit",
                        "-p",
                        "bijux_pollenomics_dev.ci.formal.consumer_observation",
                        f"--rootdir={gate.ROOT}",
                        f"--basetemp={worker_root / 'scratch'}",
                        f"--junitxml={junit}",
                        *assigned,
                    ],
                    cwd=gate.ROOT,
                    env=worker_env,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                )
            )
        _wait(processes)
    except BaseException:
        _stop(processes)
        raise
    finally:
        for log in logs:
            log.close()
    results = tuple(
        result_from_observation(
            plan=plan,
            shard=index,
            exit_code=process.returncode,
            junit=paths[index][0].read_bytes(),
            raw=paths[index][1].read_bytes(),
        )
        for index, process in enumerate(processes)
    )
    validate_results(plan, results, head=head, receipt_sha256=receipt_sha256)
