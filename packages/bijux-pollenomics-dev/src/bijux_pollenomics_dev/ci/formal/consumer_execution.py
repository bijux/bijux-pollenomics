"""Run isolated serial formal-consumer processes against one audited build.

The exact-input workflow and local full gate use the serial consumer stage.
The comparison workflow can exercise a bounded worker count against the same build.
"""

from __future__ import annotations

from collections.abc import Callable
import hashlib
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
from typing import BinaryIO, Protocol, cast

from . import gate
from .consumer_shards import (
    MAX_CONSUMER_SHARDS,
    MAX_EXPERIMENTAL_WORKERS,
    ConsumerPlan,
    build_plan,
    encode_plan,
    parse_collection,
    resolve_registry_node,
    result_from_observation,
    validate_results,
)


class _WaitStatus(Protocol):
    si_code: int
    si_status: int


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


def _report_logs(paths: tuple[Path, ...]) -> None:
    """Show bounded worker diagnostics without replacing the original failure."""
    for path in paths:
        try:
            with path.open("rb") as stream:
                stream.seek(0, os.SEEK_END)
                size = stream.tell()
                stream.seek(max(0, size - 16384))
                tail = stream.read(16384).decode("utf-8", errors="replace")
        except OSError as error:
            print(f"Cannot read formal consumer log {path.name}: {error}", flush=True)
            continue
        print(
            f"Formal consumer log {path.parent.name}/{path.name}:\n{tail}", flush=True
        )


def _require_nonreaping_wait() -> None:
    """Refuse platforms without safe nonreaping child-exit observation."""
    if sys.platform != "linux" or not all(
        hasattr(os, name)
        for name in ("waitid", "P_PID", "WEXITED", "WNOHANG", "WNOWAIT", "CLD_EXITED")
    ):
        raise ValueError("Consumer shards require Linux nonreaping waitid support")


def _stop(processes: list[subprocess.Popen[bytes]]) -> None:
    """Terminate unreaped process groups before releasing their leader IDs."""
    active = [process for process in processes if process.returncode is None]
    failure: OSError | None = None
    for sig in (signal.SIGTERM, signal.SIGKILL):
        for process in active:
            try:
                os.killpg(process.pid, sig)
            except ProcessLookupError:
                continue
            except OSError as error:
                failure = error
    for process in active:
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired as error:
            failure = OSError("Formal consumer process did not exit")
            failure.__cause__ = error
    if failure is not None:
        raise ValueError(
            "Formal consumer process group could not be stopped"
        ) from failure


def _wait(
    processes: list[subprocess.Popen[bytes]], *, timeout_seconds: float = 1200
) -> None:
    """Observe exits without reaping leaders until groups are no longer needed."""
    _require_nonreaping_wait()
    waitid = cast(Callable[[int, int, int], _WaitStatus | None], os.__dict__["waitid"])
    deadline = time.monotonic() + timeout_seconds
    try:
        while True:
            states = []
            for process in processes:
                try:
                    state = waitid(
                        os.P_PID, process.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT
                    )
                except ChildProcessError as error:
                    # Its PID can no longer be safely used as a process-group ID.
                    process.returncode = 255
                    raise ValueError(
                        "Formal consumer worker was reaped externally"
                    ) from error
                states.append(state)
            if any(
                state is not None
                and (state.si_code != os.CLD_EXITED or state.si_status != 0)
                for state in states
            ):
                raise ValueError("Formal consumer worker failed")
            if all(state is not None for state in states):
                for process in processes:
                    process.wait()
                return
            if time.monotonic() >= deadline:
                raise TimeoutError("Formal consumer worker deadline expired")
            time.sleep(0.1)
    except BaseException:
        _stop(processes)
        raise


def run_sharded_consumers(build: Path, *, worker_count: int = 2) -> None:
    """Collect and run isolated workers with the same audited proof build.

    The caller must hold the formal gate lock. The default local consumer
    stage remains serial and is available for comparison and rollback.
    """
    if (
        type(worker_count) is not int
        or not 2 <= worker_count <= MAX_EXPERIMENTAL_WORKERS
    ):
        raise ValueError("Experimental worker count is invalid")
    _require_nonreaping_wait()
    head = _checkout_head()
    env = gate.prepare_consumer_environment(
        build, environment_root=build / "sharded-consumer-environment"
    )
    receipt = gate._receipt_path(build, ".formal-gate-audits.json")
    gate.validate_audit_receipt(gate.ROOT / "formal", build)
    receipt_sha256 = hashlib.sha256(receipt.read_bytes()).hexdigest()
    try:
        _execute_workers(build, env, head, receipt_sha256, worker_count)
    finally:
        gate.validate_audit_receipt(gate.ROOT / "formal", build)
        if hashlib.sha256(receipt.read_bytes()).hexdigest() != receipt_sha256:
            raise ValueError("Formal audit receipt changed during execution")
        if _checkout_head() != head:
            raise ValueError("Formal consumer checkout changed during execution")


def _collect_plan(
    run_root: Path,
    env: dict[str, str],
    head: str,
    receipt_sha256: str,
    worker_count: int,
) -> tuple[ConsumerPlan, Path]:
    """Collect the authoritative test population and persist its assignment."""
    selected, options = _arguments()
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
        try:
            _wait([collector], timeout_seconds=300)
        except BaseException:
            log.flush()
            _report_logs((run_root / "collection.log",))
            raise
    nodes = parse_collection(collection.read_bytes())
    required = tuple(
        resolve_registry_node(nodes, module, name)
        for module, name in gate.REQUIRED_CONSUMER_TESTS
    )
    checkers = tuple(
        (resolve_registry_node(nodes, module, name), env[checker.env])
        for checker in gate.CHECKERS
        for module, name in checker.tests
    )
    plan = build_plan(
        head=head,
        receipt_sha256=receipt_sha256,
        nodes=nodes,
        required=required,
        checkers=checkers,
        shard_count=worker_count,
    )
    plan_file = run_root / "plan.json"
    with plan_file.open("xb") as stream:
        stream.write(encode_plan(plan))
    return plan, plan_file


def _start_worker(
    run_root: Path,
    env: dict[str, str],
    options: tuple[str, ...],
    plan_file: Path,
    shard: int,
    assigned: tuple[str, ...],
) -> tuple[subprocess.Popen[bytes], BinaryIO, Path, Path]:
    """Start one isolated consumer with its assigned observation outputs."""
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
    try:
        process = subprocess.Popen(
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
    except BaseException:
        log.close()
        raise
    return process, log, junit, observation


def _require_full_checkout() -> None:
    """Reject sparse or hidden tracked files in the reference collection."""
    result = subprocess.run(
        ["git", "ls-files", "-v", "-z"],
        cwd=gate.ROOT,
        capture_output=True,
        check=True,
    ).stdout
    entries = result.split(b"\0")
    if (
        len(entries) < 2
        or entries[-1] != b""
        or any(len(entry) < 3 or entry[:2] != b"H " for entry in entries[:-1])
    ):
        raise ValueError("Reference collection requires a full visible checkout")


def run_reference_plan(build: Path, *, count: int) -> Path:
    """Collect the complete population in an independently full checkout."""
    if type(count) is not int or not 1 <= count <= MAX_CONSUMER_SHARDS:
        raise ValueError("Invalid distributed consumer count")
    return _run_distributed(build, shard=None, count=count)


def run_distributed_consumer(build: Path, *, shard: int, count: int) -> Path:
    """Run one shard against an audited build; aggregate validation is required."""
    if type(count) is not int or not 1 <= count <= MAX_CONSUMER_SHARDS:
        raise ValueError("Invalid distributed consumer count")
    if type(shard) is not int or not 0 <= shard < count:
        raise ValueError("Invalid distributed consumer shard")
    return _run_distributed(build, shard=shard, count=count)


def _run_distributed(build: Path, *, shard: int | None, count: int) -> Path:
    """Bind both reference collection and workers to the same audited build."""
    _require_nonreaping_wait()
    if shard is None:
        _require_full_checkout()
    head = _checkout_head()
    gate.validate_audit_receipt(gate.ROOT / "formal", build)
    receipt = gate._receipt_path(build, ".formal-gate-build.json")
    audit = gate._receipt_path(build, ".formal-gate-audits.json")
    receipt_sha256 = hashlib.sha256(receipt.read_bytes()).hexdigest()
    audit_sha256 = hashlib.sha256(audit.read_bytes()).hexdigest()
    env = gate.prepare_consumer_environment(
        build, environment_root=build / "distributed-environment"
    )
    run_root = build / (
        "reference-consumer" if shard is None else "distributed-consumer"
    )
    run_root.mkdir()
    try:
        plan, plan_file = _collect_plan(run_root, env, head, receipt_sha256, count)
        if shard is not None:
            _, options = _arguments()
            process, log, junit, observation = _start_worker(
                run_root, env, options, plan_file, shard, plan.assignments[shard]
            )
            try:
                _wait([process])
            except BaseException:
                log.flush()
                _report_logs((run_root / f"worker-{shard}" / "pytest.log",))
                raise
            finally:
                log.close()
            result_from_observation(
                plan=plan,
                shard=shard,
                exit_code=process.returncode,
                junit=junit.read_bytes(),
                raw=observation.read_bytes(),
            )
    finally:
        gate.validate_audit_receipt(gate.ROOT / "formal", build)
        if hashlib.sha256(receipt.read_bytes()).hexdigest() != receipt_sha256:
            raise ValueError("Formal build receipt changed during execution")
        if hashlib.sha256(audit.read_bytes()).hexdigest() != audit_sha256:
            raise ValueError("Formal audit receipt changed during execution")
        if _checkout_head() != head:
            raise ValueError("Formal consumer checkout changed during execution")
        if shard is None:
            _require_full_checkout()
    return run_root


def _execute_workers(
    build: Path,
    env: dict[str, str],
    head: str,
    receipt_sha256: str,
    worker_count: int = 2,
) -> None:
    _require_nonreaping_wait()
    run_root = Path(tempfile.mkdtemp(prefix="consumer-shards-", dir=build))
    print(f"Formal consumer shard evidence: {run_root}", flush=True)
    plan, plan_file = _collect_plan(run_root, env, head, receipt_sha256, worker_count)
    _, options = _arguments()
    processes: list[subprocess.Popen[bytes]] = []
    logs = []
    paths: list[tuple[Path, Path]] = []
    try:
        for shard, assigned in enumerate(plan.assignments):
            process, log, junit, observation = _start_worker(
                run_root, env, options, plan_file, shard, assigned
            )
            logs.append(log)
            paths.append((junit, observation))
            processes.append(process)
    except BaseException:
        _stop(processes)
        raise
    else:
        # _wait owns cleanup after all workers have started.
        try:
            _wait(processes)
        except BaseException:
            for log in logs:
                log.flush()
            _report_logs(tuple(path.parent / "pytest.log" for path, _ in paths))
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
    _report_logs(tuple(path.parent / "pytest.log" for path, _ in paths))
