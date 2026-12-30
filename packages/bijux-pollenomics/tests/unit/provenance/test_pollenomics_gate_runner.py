from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
import time

import pytest

from bijux_pollenomics.provenance.gate_runner import main
from bijux_pollenomics.provenance.gates import run_recorded_gate
from bijux_pollenomics.provenance.release_evidence import ReleaseEvidenceError


def _arguments(root: Path, command: list[str]) -> list[str]:
    source = root / "inputs/source.txt"
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_text("stable\n", encoding="utf-8")
    return [
        "--repository-root",
        str(root),
        "--gate-id",
        "science",
        "--artifacts-directory",
        "artifacts/release-verification/gates",
        "--junit-path",
        "artifacts/release-verification/gates/science.junit.xml",
        "--input",
        "inputs/source.txt",
        "--environment",
        "PYTHONIOENCODING=utf-8",
        "--",
        *command,
    ]


def test_runner_preserves_exact_command_and_returns_success(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    junit = "artifacts/release-verification/gates/science.junit.xml"
    command = [
        sys.executable,
        "-c",
        (
            "from pathlib import Path; import sys; "
            "Path(sys.argv[1]).write_text('<testsuite/>\\n'); print(sys.argv[2])"
        ),
        junit,
        "literal argument with spaces",
    ]

    result = main(_arguments(tmp_path, command))
    summary = json.loads(capfd.readouterr().out)
    record = json.loads(
        (tmp_path / "artifacts/release-verification/gates/science.json").read_text(
            encoding="utf-8"
        )
    )

    assert result == 0
    assert summary["status"] == "PASS"
    assert record["argv"] == command
    assert record["environment"] == {"PYTHONIOENCODING": "utf-8"}
    assert (
        tmp_path / "artifacts/release-verification/gates/science.stdout.log"
    ).read_text(encoding="utf-8") == "literal argument with spaces\n"


def test_runner_replaces_only_its_previous_regular_junit(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    junit = tmp_path / "artifacts/release-verification/gates/science.junit.xml"
    junit.parent.mkdir(parents=True)
    junit.write_text("stale\n", encoding="utf-8")
    command = [
        sys.executable,
        "-c",
        "from pathlib import Path; Path('artifacts/release-verification/gates/science.junit.xml').write_text('<testsuite/>\\n')",
    ]

    first = main(_arguments(tmp_path, command))
    capfd.readouterr()
    second = main(_arguments(tmp_path, command))
    capfd.readouterr()

    assert first == second == 0
    assert junit.read_text(encoding="utf-8") == "<testsuite/>\n"


def test_runner_returns_failure_status_without_hiding_record(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    command = [
        sys.executable,
        "-c",
        "from pathlib import Path; Path('artifacts/release-verification/gates/science.junit.xml').write_text('<testsuite failures=\"1\"/>\\n'); raise SystemExit(5)",
    ]

    result = main(_arguments(tmp_path, command))
    summary = json.loads(capfd.readouterr().out)

    assert result == 1
    assert summary["status"] == "FAIL"
    assert (tmp_path / "artifacts/release-verification/gates/science.json").is_file()


def test_runner_refuses_duplicate_environment_and_unsafe_junit(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    command = [sys.executable, "-c", "raise SystemExit(0)"]
    arguments = _arguments(tmp_path, command)
    separator = arguments.index("--")
    arguments[separator:separator] = ["--environment", "PYTHONIOENCODING=ascii"]

    duplicate_result = main(arguments)
    duplicate_error = capfd.readouterr().err

    unsafe = _arguments(tmp_path, command)
    unsafe[unsafe.index("artifacts/release-verification/gates/science.junit.xml")] = (
        "artifacts/outside.xml"
    )
    unsafe_result = main(unsafe)
    unsafe_error = capfd.readouterr().err

    assert duplicate_result == unsafe_result == 2
    assert "duplicate environment" in duplicate_error
    assert "JUnit path" in unsafe_error


@pytest.mark.parametrize(
    "directory",
    [
        "artifacts",
        "artifacts/release-verification",
        "artifacts/release-verification/gates",
    ],
)
def test_runner_refuses_an_aliased_output_directory(
    tmp_path: Path, capfd: pytest.CaptureFixture[str], directory: str
) -> None:
    root = tmp_path / "checkout"
    output = root / directory
    output.parent.mkdir(parents=True)
    alias_target = tmp_path / "another-output"
    alias_target.mkdir()
    marker = alias_target / "marker.txt"
    marker.write_text("unrelated output\n", encoding="utf-8")
    output.symlink_to(alias_target, target_is_directory=True)

    assert main(_arguments(root, [sys.executable, "-c", "raise SystemExit(0)"])) == 2
    assert "unsafe JUnit parent directory" in capfd.readouterr().err
    assert list(alias_target.iterdir()) == [marker]
    assert marker.read_text(encoding="utf-8") == "unrelated output\n"


def test_runner_refuses_an_aliased_junit_leaf(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    junit = tmp_path / "artifacts/release-verification/gates/science.junit.xml"
    junit.parent.mkdir(parents=True)
    marker = tmp_path / "separate-output.txt"
    marker.write_text("separate output\n", encoding="utf-8")
    junit.symlink_to(marker)

    assert (
        main(_arguments(tmp_path, [sys.executable, "-c", "raise SystemExit(0)"])) == 2
    )
    assert "not a regular file" in capfd.readouterr().err
    assert junit.is_symlink()
    assert marker.read_text(encoding="utf-8") == "separate output\n"


def test_concurrent_runner_cannot_remove_in_flight_junit(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    junit = tmp_path / "artifacts/release-verification/gates/science.junit.xml"
    ready = tmp_path / "ready"
    release = tmp_path / "release"
    first = _arguments(
        tmp_path,
        [
            sys.executable,
            "-c",
            "from pathlib import Path; import sys, time\n"
            "junit, ready, release = map(Path, sys.argv[1:])\n"
            "junit.write_text('<testsuite/>\\n')\n"
            "ready.touch()\n"
            "while not release.exists(): time.sleep(.01)\n",
            str(junit),
            str(ready),
            str(release),
        ],
    )
    second = list(first[: first.index("--") + 1]) + [
        sys.executable,
        "-c",
        "raise SystemExit('unexpected concurrent command')",
    ]
    with ThreadPoolExecutor(max_workers=1) as pool:
        active = pool.submit(main, first)
        try:
            deadline = time.monotonic() + 10
            while (
                not ready.exists() and not active.done() and time.monotonic() < deadline
            ):
                time.sleep(0.01)
            assert ready.is_file()
            assert main(second) == 2
            assert "already reserved" in capfd.readouterr().err
            with pytest.raises(ReleaseEvidenceError, match="already reserved"):
                run_recorded_gate(
                    tmp_path,
                    gate_id="science",
                    argv=[sys.executable, "-c", "raise SystemExit(0)"],
                    environment={},
                    input_paths=["inputs/source.txt"],
                    artifacts_directory=junit.parent.relative_to(tmp_path).as_posix(),
                    junit_path=junit.relative_to(tmp_path).as_posix(),
                )
            assert junit.read_text() == "<testsuite/>\n"
            independent_junit = junit.with_name("independent.junit.xml")
            independent = list(second[: second.index("--") + 1]) + [
                sys.executable,
                "-c",
                "from pathlib import Path; import sys; Path(sys.argv[1]).write_text('<testsuite/>')",
                str(independent_junit),
            ]
            independent[independent.index("--gate-id") + 1] = "independent"
            independent[independent.index("--junit-path") + 1] = (
                independent_junit.relative_to(tmp_path).as_posix()
            )
            assert main(independent) == 0
            assert independent_junit.read_text() == "<testsuite/>"
            assert junit.read_text() == "<testsuite/>\n"
        finally:
            release.touch()
        assert active.result(timeout=10) == 0
    assert main(list(first)) == 0
