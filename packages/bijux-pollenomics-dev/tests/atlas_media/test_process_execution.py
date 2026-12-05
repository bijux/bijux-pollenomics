from __future__ import annotations

import asyncio
from contextlib import suppress
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import tempfile
import time
from typing import Any, cast
import venv

import pytest

from bijux_pollenomics_dev.ci.atlas_media import AtlasMediaError, process_execution


@pytest.mark.skipif(os.name != "posix", reason="POSIX process-group contract")
def test_group_signal_permission_denied_then_group_disappears(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class ExitedLeader:
        pid = 123456
        returncode = 0

        async def wait(self) -> int:
            return 0

    calls: list[int] = []

    def signal_group(pid: int, sig: int) -> None:
        calls.append(sig)
        if sig == signal.SIGTERM:
            return
        if sig == signal.SIGKILL or calls.count(0) <= 3:
            raise PermissionError("transient permission denial")
        raise ProcessLookupError("group disappeared")

    monkeypatch.setattr(os, "killpg", signal_group)
    result = asyncio.run(
        process_execution._terminate_async_process_tree(
            cast(asyncio.subprocess.Process, ExitedLeader()), grace_seconds=0.2
        )
    )
    assert result == "process_group_exited"
    assert calls == [signal.SIGTERM, 0, signal.SIGKILL, 0, 0, 0]


@pytest.mark.skipif(os.name != "posix", reason="POSIX process-group contract")
@pytest.mark.parametrize("deny_term", [False, True])
def test_persistent_group_permission_denial_reports_bounded_error(
    monkeypatch: pytest.MonkeyPatch, deny_term: bool
) -> None:
    class ExitedLeader:
        pid = 123456
        returncode = 0

        async def wait(self) -> int:
            return 0

    def signal_group(pid: int, sig: int) -> None:
        if deny_term or sig != signal.SIGTERM:
            raise PermissionError("persistent permission denial")

    monkeypatch.setattr(os, "killpg", signal_group)
    started = time.monotonic()
    with pytest.raises(process_execution.BoundedProcessError, match="process group"):
        asyncio.run(
            process_execution._terminate_async_process_tree(
                cast(asyncio.subprocess.Process, ExitedLeader()), grace_seconds=0.06
            )
        )
    assert time.monotonic() - started < 1


@pytest.mark.skipif(sys.platform != "darwin", reason="macOS process-group behavior")
@pytest.mark.parametrize("_attempt", range(5))
def test_macos_exited_leader_with_inherited_pipe_terminates_cleanly(
    tmp_path: Path, _attempt: int
) -> None:
    completed = process_execution.run_bounded_argv(
        (
            sys.executable,
            "-c",
            "import subprocess,sys;subprocess.Popen([sys.executable,'-c','import time; time.sleep(60)'])",
        ),
        cwd=tmp_path,
        timeout_seconds=0.3,
    )
    assert completed.timed_out is True
    assert completed.termination in {
        "terminated_process_group",
        "killed_process_group",
        "process_group_exited",
    }


@pytest.mark.skipif(os.name != "posix", reason="POSIX process-group contract")
def test_cancellation_does_not_hide_cleanup_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    terminate = process_execution._terminate_async_process_tree
    started = asyncio.Event()

    async def fail_after_cleanup(
        process: asyncio.subprocess.Process, *, grace_seconds: float
    ) -> str:
        await terminate(process, grace_seconds=grace_seconds)
        raise process_execution.BoundedProcessError(
            "process group cleanup not verified"
        )

    spawn = asyncio.create_subprocess_exec

    async def announce_spawn(*args: Any, **kwargs: Any) -> asyncio.subprocess.Process:
        process = await spawn(*args, **kwargs)
        started.set()
        return process

    monkeypatch.setattr(
        process_execution, "_terminate_async_process_tree", fail_after_cleanup
    )
    monkeypatch.setattr(asyncio, "create_subprocess_exec", announce_spawn)

    async def run_and_cancel() -> None:
        task = asyncio.create_task(
            process_execution._run_bounded_argv(
                (sys.executable, "-c", "import time;time.sleep(60)"),
                cwd=tmp_path,
                timeout_seconds=5,
                max_output_bytes=1024,
            )
        )
        await asyncio.wait_for(started.wait(), timeout=5)
        task.cancel()
        with pytest.raises(
            process_execution.BoundedProcessError, match="cleanup not verified"
        ):
            await task

    asyncio.run(run_and_cancel())


def test_bounded_argv_resolves_executable_and_captures_bytes(tmp_path: Path) -> None:
    completed = process_execution.run_bounded_argv(
        (sys.executable, "-c", "import sys;sys.stdout.buffer.write(b'bounded')"),
        cwd=tmp_path,
        timeout_seconds=5,
    )

    assert completed.command[0] == os.path.abspath(sys.executable)
    assert completed.returncode == 0
    assert completed.stdout == b"bounded"
    assert completed.stderr == b""
    assert completed.timed_out is False
    assert completed.termination == "not_required"


@pytest.mark.parametrize(
    "command",
    [(), ("definitely-not-a-bijux-executable",), (sys.executable, "bad\0argument")],
)
def test_bounded_argv_rejects_invalid_or_unavailable_commands(
    tmp_path: Path, command: tuple[str, ...]
) -> None:
    with pytest.raises(process_execution.BoundedProcessError):
        process_execution.run_bounded_argv(
            command,
            cwd=tmp_path,
            timeout_seconds=5,
        )


def test_bounded_argv_rejects_output_over_configured_limit(tmp_path: Path) -> None:
    with pytest.raises(process_execution.BoundedProcessError, match="stdout exceeded"):
        process_execution.run_bounded_argv(
            (sys.executable, "-c", "print('12345', end='')"),
            cwd=tmp_path,
            timeout_seconds=5,
            max_output_bytes=4,
        )


@pytest.mark.parametrize("limit", [0, -1, 1.5, True])
def test_output_byte_limit_must_be_a_positive_integer_before_spawn(
    tmp_path: Path, limit: object
) -> None:
    marker = tmp_path / "spawned"
    with pytest.raises(process_execution.BoundedProcessError, match="max_output_bytes"):
        process_execution.run_bounded_argv(
            (
                sys.executable,
                "-c",
                f"from pathlib import Path;Path({str(marker)!r}).touch()",
            ),
            cwd=tmp_path,
            timeout_seconds=3,
            max_output_bytes=limit,  # type: ignore[arg-type]
        )
    assert not marker.exists()


@pytest.mark.parametrize("stream", ["stdout", "stderr"])
def test_output_limit_stops_running_producer_before_following_work(
    tmp_path: Path, stream: str
) -> None:
    marker = tmp_path / "continued"
    command = (
        sys.executable,
        "-c",
        "import sys,time;from pathlib import Path;"
        f"stream=sys.{stream}.buffer;"
        "stream.write(b'x'*8192);stream.flush();time.sleep(0.5);"
        f"Path({str(marker)!r}).write_text('continued')",
    )
    with pytest.raises(
        process_execution.BoundedProcessError, match=f"{stream} exceeded"
    ):
        process_execution.run_bounded_argv(
            command, cwd=tmp_path, timeout_seconds=3, max_output_bytes=1024
        )
    assert not marker.exists()


def test_output_capture_does_not_create_temporary_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def unexpected_tempfile(*args: object, **kwargs: object) -> None:
        raise AssertionError("diagnostic capture must not create temporary files")

    monkeypatch.setattr(tempfile, "TemporaryFile", unexpected_tempfile)
    completed = process_execution.run_bounded_argv(
        (sys.executable, "-c", "print('ok')"), cwd=tmp_path, timeout_seconds=3
    )
    assert completed.stdout == b"ok\n"


def test_stdout_and_stderr_are_drained_concurrently(tmp_path: Path) -> None:
    code = (
        "import os,threading;"
        "a=threading.Thread(target=lambda:os.write(1,b'a'*262144));"
        "b=threading.Thread(target=lambda:os.write(2,b'b'*262144));"
        "a.start();b.start();a.join();b.join()"
    )
    completed = process_execution.run_bounded_argv(
        (sys.executable, "-c", code),
        cwd=tmp_path,
        timeout_seconds=5,
        max_output_bytes=262144,
    )
    assert completed.stdout == b"a" * 262144
    assert completed.stderr == b"b" * 262144
    assert not completed.timed_out


@pytest.mark.skipif(
    sys.implementation.name != "cpython", reason="CPython buffer accounting"
)
def test_completed_capture_does_not_duplicate_both_large_streams(
    tmp_path: Path,
) -> None:
    size = 8 * 1024 * 1024
    child = f"import os;os.write(1,b'a'*{size});os.write(2,b'b'*{size})"
    wrapper = (
        "import sys,tracemalloc;from pathlib import Path;"
        "from bijux_pollenomics_dev.ci.atlas_media.process_execution import run_bounded_argv;"
        "tracemalloc.start();"
        f"r=run_bounded_argv((sys.executable,'-c',{child!r}),cwd=Path({str(tmp_path)!r}),"
        f"timeout_seconds=10,max_output_bytes={size});"
        "assert len(r.stdout)==len(r.stderr)==" + str(size) + ";"
        "print(tracemalloc.get_traced_memory()[1])"
    )
    completed = subprocess.run(
        (sys.executable, "-c", wrapper),
        capture_output=True,
        text=True,
        timeout=20,
        check=True,
    )
    assert int(completed.stdout) < 3 * size + 3 * 1024 * 1024


def test_continuous_output_is_refused_before_timeout(tmp_path: Path) -> None:
    start = time.monotonic()
    with pytest.raises(process_execution.BoundedProcessError, match="stdout exceeded"):
        process_execution.run_bounded_argv(
            (
                sys.executable,
                "-c",
                "import os,time\nwhile True:\n os.write(1,b'x'*1024)\n time.sleep(.01)",
            ),
            cwd=tmp_path,
            timeout_seconds=5,
            max_output_bytes=4096,
        )
    assert time.monotonic() - start < 3


def test_timeout_keeps_output_already_written(tmp_path: Path) -> None:
    completed = process_execution.run_bounded_argv(
        (
            sys.executable,
            "-c",
            "import os,time;os.write(1,b'partial-out');os.write(2,b'partial-err');time.sleep(10)",
        ),
        cwd=tmp_path,
        timeout_seconds=0.3,
        max_output_bytes=4096,
    )
    assert completed.timed_out
    assert completed.stdout == b"partial-out"
    assert completed.stderr == b"partial-err"


def test_logged_command_timeout_is_bounded_and_receipted(tmp_path: Path) -> None:
    root = tmp_path / "artifacts/media"
    root.mkdir(parents=True)
    stdout_path = root / "bounded.stdout.log"
    stderr_path = root / "bounded.stderr.log"

    with pytest.raises(AtlasMediaError, match="exceeded"):
        process_execution._run_logged(
            (sys.executable, "-c", "import time; time.sleep(2)"),
            cwd=tmp_path,
            stdout_path=stdout_path,
            stderr_path=stderr_path,
            timeout_seconds=0.05,
        )

    receipt = json.loads((root / "bounded.execution.json").read_text(encoding="utf-8"))
    assert receipt["command"] == [
        os.path.abspath(sys.executable),
        "-c",
        "import time; time.sleep(2)",
    ]
    assert receipt["timed_out"] is True
    assert receipt["exit_status"] is None
    assert receipt["duration_seconds"] < 1


def _announcing_descendant(port: int, *, resist_term: bool = False) -> str:
    setup = "import os,signal,socket,time;" if resist_term else "import os,socket,time;"
    if resist_term:
        setup += "signal.signal(signal.SIGTERM,signal.SIG_IGN);"
    return (
        setup + f"ready=socket.create_connection(('127.0.0.1',{port}),timeout=5);"
        "ready.sendall((str(os.getpid())+'\\n').encode('ascii'));ready.close();"
        "time.sleep(60)"
    )


def _wait_for_descendant_before_termination(
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[socket.socket, list[tuple[int, float]]]:
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    listener.setblocking(False)
    ready_children: list[tuple[int, float]] = []
    terminate = process_execution._terminate_async_process_tree

    async def terminate_after_ready(
        process: asyncio.subprocess.Process, *, grace_seconds: float
    ) -> str:
        try:
            loop = asyncio.get_running_loop()
            connection, _ = await asyncio.wait_for(
                loop.sock_accept(listener), timeout=5
            )
            with connection:
                connection.setblocking(False)
                announced = bytearray()
                while b"\n" not in announced:
                    chunk = await asyncio.wait_for(
                        loop.sock_recv(connection, 64), timeout=1
                    )
                    if not chunk or len(announced) + len(chunk) > 64:
                        raise AssertionError("invalid descendant readiness message")
                    announced.extend(chunk)
            ready_children.append(
                (int(announced.partition(b"\n")[0]), time.perf_counter())
            )
        finally:
            # Even a failed readiness handshake must reap the spawned group.
            termination = await terminate(process, grace_seconds=grace_seconds)
        return termination

    monkeypatch.setattr(
        process_execution, "_terminate_async_process_tree", terminate_after_ready
    )
    return listener, ready_children


@pytest.mark.skipif(os.name != "posix", reason="POSIX process-group contract")
def test_logged_timeout_terminates_descendant_process_group(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "artifacts/media"
    root.mkdir(parents=True)
    listener, ready_children = _wait_for_descendant_before_termination(monkeypatch)
    command = (
        sys.executable,
        "-c",
        (
            "import subprocess,sys,time; "
            "subprocess.Popen([sys.executable,'-c',"
            f"{_announcing_descendant(listener.getsockname()[1])!r}]); "
            "time.sleep(60)"
        ),
    )

    with listener, pytest.raises(AtlasMediaError, match="exceeded"):
        process_execution._run_logged(
            command,
            cwd=tmp_path,
            stdout_path=root / "tree.stdout.log",
            stderr_path=root / "tree.stderr.log",
            timeout_seconds=0.2,
        )

    assert len(ready_children) == 1
    receipt = json.loads((root / "tree.execution.json").read_text(encoding="utf-8"))
    assert receipt["timed_out"] is True
    pid = ready_children[0][0]
    with pytest.raises(ProcessLookupError):
        os.kill(pid, 0)


@pytest.mark.skipif(os.name != "posix", reason="POSIX process-group contract")
def test_timeout_kills_term_resistant_descendant_holding_output_pipes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "artifacts/media"
    root.mkdir(parents=True)
    listener, ready_children = _wait_for_descendant_before_termination(monkeypatch)
    command = (
        sys.executable,
        "-c",
        (
            "import subprocess,sys,time;"
            "subprocess.Popen([sys.executable,'-c',"
            f"{_announcing_descendant(listener.getsockname()[1], resist_term=True)!r}]);"
            "time.sleep(60)"
        ),
    )
    with listener, pytest.raises(AtlasMediaError, match="exceeded"):
        process_execution._run_logged(
            command,
            cwd=tmp_path,
            stdout_path=root / "resistant.stdout.log",
            stderr_path=root / "resistant.stderr.log",
            timeout_seconds=0.2,
        )

    assert len(ready_children) == 1
    assert time.perf_counter() - ready_children[0][1] < 2
    receipt = json.loads(
        (root / "resistant.execution.json").read_text(encoding="utf-8")
    )
    assert receipt["timed_out"] is True
    assert receipt["termination"] == "killed_process_group"
    pid = ready_children[0][0]
    with pytest.raises(ProcessLookupError):
        os.kill(pid, 0)


@pytest.mark.skipif(os.name != "posix", reason="POSIX process-group contract")
def test_output_overflow_kills_term_resistant_descendant(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    listener, ready_children = _wait_for_descendant_before_termination(monkeypatch)
    command = (
        sys.executable,
        "-c",
        (
            "import os,subprocess,sys,time;"
            "subprocess.Popen([sys.executable,'-c',"
            f"{_announcing_descendant(listener.getsockname()[1], resist_term=True)!r}]);"
            "os.write(1,b'x'*8192);time.sleep(60)"
        ),
    )
    with (
        listener,
        pytest.raises(process_execution.BoundedProcessError, match="stdout exceeded"),
    ):
        process_execution.run_bounded_argv(
            command, cwd=tmp_path, timeout_seconds=3, max_output_bytes=1024
        )
    assert len(ready_children) == 1
    with pytest.raises(ProcessLookupError):
        os.kill(ready_children[0][0], 0)


@pytest.mark.skipif(os.name != "posix", reason="POSIX process-group contract")
def test_exited_leader_with_inherited_output_pipe_times_out_and_reaps_group(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    listener, ready_children = _wait_for_descendant_before_termination(monkeypatch)
    command = (
        sys.executable,
        "-c",
        (
            "import subprocess,sys;"
            "subprocess.Popen([sys.executable,'-c',"
            f"{_announcing_descendant(listener.getsockname()[1], resist_term=True)!r}])"
        ),
    )
    with listener:
        completed = process_execution.run_bounded_argv(
            command, cwd=tmp_path, timeout_seconds=0.3, max_output_bytes=1024
        )
    assert completed.returncode == 0
    assert completed.timed_out
    assert completed.termination == "killed_process_group"
    assert len(ready_children) == 1
    with pytest.raises(ProcessLookupError):
        os.kill(ready_children[0][0], 0)


@pytest.mark.skipif(os.name != "posix", reason="POSIX process-group contract")
def test_capture_error_terminates_descendant(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    listener, ready_children = _wait_for_descendant_before_termination(monkeypatch)

    async def failed_capture(*args: object, **kwargs: object) -> None:
        raise OSError("pipe read failed")

    monkeypatch.setattr(process_execution, "_capture_output", failed_capture)
    command = (
        sys.executable,
        "-c",
        (
            "import subprocess,sys,time;"
            "subprocess.Popen([sys.executable,'-c',"
            f"{_announcing_descendant(listener.getsockname()[1])!r}]);"
            "time.sleep(60)"
        ),
    )
    with (
        listener,
        pytest.raises(
            process_execution.BoundedProcessError, match="output capture failed"
        ),
    ):
        process_execution.run_bounded_argv(
            command, cwd=tmp_path, timeout_seconds=3, max_output_bytes=1024
        )
    assert len(ready_children) == 1
    with pytest.raises(ProcessLookupError):
        os.kill(ready_children[0][0], 0)


@pytest.mark.skipif(os.name != "posix", reason="Actual symlinked virtualenv contract")
def test_symlinked_python_preserves_virtualenv_and_its_dependency(
    tmp_path: Path,
) -> None:
    environment = tmp_path / "isolated-venv"
    venv.EnvBuilder(with_pip=False, symlinks=True).create(environment)
    python = environment / "bin" / "python"
    assert python.is_symlink()
    inspected = process_execution.run_bounded_argv(
        (
            str(python),
            "-I",
            "-c",
            "import json,sys,sysconfig;print(json.dumps({'prefix':sys.prefix,'purelib':sysconfig.get_path('purelib')}))",
        ),
        cwd=tmp_path,
        timeout_seconds=10,
    )
    assert inspected.returncode == 0, inspected.stderr
    location = json.loads(inspected.stdout)
    assert Path(location["prefix"]) == environment
    dependency = Path(location["purelib"]) / "venv_only_dependency.py"
    dependency.write_text("VALUE = 'exclusive virtualenv dependency'\n")
    completed = process_execution.run_bounded_argv(
        (
            str(python),
            "-I",
            "-c",
            "import json,sys,venv_only_dependency as d;print(json.dumps({'prefix':sys.prefix,'dependency':d.__file__,'value':d.VALUE}))",
        ),
        cwd=tmp_path,
        timeout_seconds=10,
    )
    assert completed.returncode == 0, completed.stderr
    assert completed.command[0] == str(python)
    assert json.loads(completed.stdout) == {
        "prefix": str(environment),
        "dependency": str(dependency),
        "value": "exclusive virtualenv dependency",
    }


def test_path_lookup_preserves_executable_symlink_spelling(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    executable = tmp_path / "selected-python"
    executable.symlink_to(sys.executable)
    monkeypatch.setenv("PATH", str(tmp_path))
    completed = process_execution.run_bounded_argv(
        ("selected-python", "-c", "print('selected')"), cwd=tmp_path, timeout_seconds=5
    )
    assert completed.command[0] == str(executable)
    assert completed.returncode == 0 and completed.stdout == b"selected\n"


@pytest.mark.parametrize("kind", ["broken", "directory", "nonexecutable"])
def test_executable_link_target_must_still_be_available_regular_and_executable(
    tmp_path: Path, kind: str
) -> None:
    target = tmp_path / "target"
    if kind == "directory":
        target.mkdir()
    elif kind == "nonexecutable":
        target.write_text("not executable")
        target.chmod(0o600)
    executable = tmp_path / "selected"
    executable.symlink_to(target)
    with pytest.raises(process_execution.BoundedProcessError):
        process_execution.run_bounded_argv(
            (str(executable),), cwd=tmp_path, timeout_seconds=5
        )


@pytest.mark.skipif(os.name != "posix", reason="POSIX caller-interruption contract")
@pytest.mark.parametrize("resist_term", [False, True])
def test_public_caller_sigint_reaps_producer_and_preserves_interruption(
    tmp_path: Path, resist_term: bool
) -> None:
    ready_path = tmp_path / "producer-ready.json"
    child_code = (
        "import json,os,signal,time;from pathlib import Path;"
        + ("signal.signal(signal.SIGTERM,signal.SIG_IGN);" if resist_term else "")
        + f"ready=Path({str(ready_path)!r});"
        "ready.with_suffix('.pending').write_text(json.dumps("
        "{'pid':os.getpid(),'pgid':os.getpgrp()}));"
        "ready.with_suffix('.pending').replace(ready);time.sleep(60)"
    )
    wrapper_code = (
        "from pathlib import Path;"
        "from bijux_pollenomics_dev.ci.atlas_media.process_execution "
        "import run_bounded_argv;"
        f"run_bounded_argv(({sys.executable!r},'-c',{child_code!r}),"
        f"cwd=Path({str(tmp_path)!r}),timeout_seconds=5,max_output_bytes=4096);"
        "print('unexpected completion')"
    )
    process_group: int | None = None
    with (
        (tmp_path / "caller.stdout").open("wb") as stdout,
        (tmp_path / "caller.stderr").open("wb") as stderr,
    ):
        caller = subprocess.Popen(
            (sys.executable, "-c", wrapper_code),
            stdout=stdout,
            stderr=stderr,
            start_new_session=True,
        )
        try:
            deadline = time.monotonic() + 4
            while not ready_path.exists():
                assert caller.poll() is None, "public caller exited before readiness"
                assert time.monotonic() < deadline, (
                    "producer did not announce readiness"
                )
                time.sleep(0.01)
            child = json.loads(ready_path.read_text())
            pid = int(child["pid"])
            process_group = int(child["pgid"])
            assert process_group == pid and process_group != os.getpgrp()
            os.kill(caller.pid, signal.SIGINT)
            returncode = caller.wait(timeout=8)
            assert returncode != 0
            assert b"KeyboardInterrupt" in (tmp_path / "caller.stderr").read_bytes()
            assert (
                b"unexpected completion"
                not in (tmp_path / "caller.stdout").read_bytes()
            )
            with pytest.raises(ProcessLookupError):
                os.kill(pid, 0)
            with pytest.raises(ProcessLookupError):
                os.killpg(process_group, 0)
        finally:
            # If startup failed before its PID was known, allow the owned
            # bounded invocation to reach its own deadline before stopping it.
            if process_group is None and caller.poll() is None:
                with suppress(subprocess.TimeoutExpired):
                    caller.wait(timeout=8)
            if process_group is None and ready_path.exists():
                process_group = int(json.loads(ready_path.read_text())["pgid"])
            if process_group is not None:
                with suppress(ProcessLookupError):
                    os.killpg(process_group, signal.SIGKILL)
            if caller.poll() is None:
                os.killpg(caller.pid, signal.SIGKILL)
            caller.wait(timeout=3)


@pytest.mark.skipif(os.name != "posix", reason="POSIX task-cancellation contract")
def test_async_cancellation_reaps_process_and_reraises(tmp_path: Path) -> None:
    ready_path = tmp_path / "async-ready.json"
    command = (
        sys.executable,
        "-c",
        "import os,time;from pathlib import Path;"
        f"ready=Path({str(ready_path)!r});"
        "ready.with_suffix('.pending').write_text(str(os.getpid()));"
        "ready.with_suffix('.pending').replace(ready);time.sleep(60)",
    )

    async def exercise() -> None:
        task = asyncio.create_task(
            process_execution._run_bounded_argv(
                command, cwd=tmp_path, timeout_seconds=5, max_output_bytes=4096
            )
        )
        pid: int | None = None
        try:
            deadline = time.monotonic() + 4
            while not ready_path.exists():
                assert not task.done(), "producer exited before readiness"
                assert time.monotonic() < deadline, (
                    "producer did not announce readiness"
                )
                await asyncio.sleep(0.01)
            pid = int(ready_path.read_text())
            assert os.getpgid(pid) == pid and pid != os.getpgrp()
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await asyncio.wait_for(task, timeout=5)
            with pytest.raises(ProcessLookupError):
                os.kill(pid, 0)
        finally:
            if not task.done():
                with suppress(TimeoutError, asyncio.CancelledError):
                    await asyncio.wait_for(task, timeout=8)
            if pid is None and ready_path.exists():
                pid = int(ready_path.read_text())
            if pid is not None:
                with suppress(ProcessLookupError):
                    os.killpg(pid, signal.SIGKILL)

    asyncio.run(exercise())
