"""Full-test entry points preserve selection, runtime options and artifact roots."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[4]
PACKAGES = (
    "bijux-pollenomics",
    "pollenomics",
    "bijux-pollenomics-dev",
    "bijux-pollenomics-lra",
)


def _make(
    *args: str, cwd: Path = ROOT, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["make", *args],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )


@pytest.mark.parametrize("target", ["test-all", "test-all-plus-run-time"])
def test_full_root_dispatch_and_each_package_offer_the_target(target: str) -> None:
    root = _make(
        "-n",
        target,
        "ROOT_CHECK_ENV_PREREQS=",
        "ROOT_CHECK_ENV_COMMAND=true",
        "ROOT_CLEAN_ROOT_ARTIFACTS_COMMAND=true",
    )
    assert root.returncode == 0, root.stderr
    assert all(package in root.stdout for package in PACKAGES)
    for package in PACKAGES:
        result = _make(
            "-n",
            "-C",
            str(ROOT / "packages" / package),
            "-f",
            str(ROOT / "makes" / "packages" / f"{package}.mk"),
            f"MONOREPO_ROOT={ROOT}",
            f"PROJECT_DIR={ROOT / 'packages' / package}",
            target,
        )
        assert result.returncode == 0, f"{package}: {result.stdout}\n{result.stderr}"
        assert "No rule to make target" not in result.stderr


@pytest.mark.parametrize("cwd", [ROOT, ROOT / "packages" / "bijux-pollenomics"])
@pytest.mark.parametrize("explicit_root", [False, True])
@pytest.mark.parametrize("custom_cache", [False, True])
def test_pytest_cache_uses_repository_artifacts_from_both_entry_directories(
    tmp_path: Path, cwd: Path, explicit_root: bool, custom_cache: bool
) -> None:
    (tmp_path / "cache_probe.py").write_text(
        "def pytest_sessionstart(session):\n    print('PROBE_CACHE=' + str(session.config.cache._cachedir))\n"
    )
    (tmp_path / "test_probe.py").write_text("def test_probe(): pass\n")
    env = os.environ.copy()
    env.update(
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
        PYTHONPATH=str(tmp_path),
        PYTHONDONTWRITEBYTECODE="1",
    )
    env.pop("PYTEST_ADDOPTS", None)
    command = [sys.executable, "-m", "pytest", "-c", str(ROOT / "configs/pytest.ini")]
    if explicit_root:
        command += ["--rootdir", str(ROOT)]
    expected = ROOT / "artifacts/root/pytest-cache"
    if custom_cache:
        expected = tmp_path / "custom-cache"
        command += ["-o", f"cache_dir={expected}"]
    command += [
        "-p",
        "cache_probe",
        "--collect-only",
        "-s",
        str(tmp_path / "test_probe.py"),
    ]
    result = subprocess.run(
        command,
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert f"PROBE_CACHE={expected}" in result.stdout


@pytest.mark.parametrize("target", ["test-all", "test-all-plus-run-time"])
def test_full_host_entry_runs_slow_and_generated_once_with_runtime_options(
    tmp_path: Path, target: str
) -> None:
    fixture = tmp_path / "fixture"
    fixture.mkdir()
    output = tmp_path / "observed.jsonl"
    (fixture / "test_control.py").write_text(
        """import json, os\nimport pytest\n\ndef record(request, label):\n    with open(os.environ["BIJUX_TEST_RECORD"], "a", encoding="utf-8") as stream:\n        stream.write(json.dumps({"label": label, "timeout": request.config.getini("timeout"), "durations": request.config.getoption("durations")}) + "\\n")\n\n@pytest.mark.slow\ndef test_slow(request): record(request, "slow")\n\ndef test_ordinary(request): record(request, "ordinary")\n\n@pytest.mark.generated_artifacts\ndef test_generated(request): record(request, "generated")\n"""
    )
    env = os.environ.copy()
    env.update(BIJUX_TEST_RECORD=str(output), PYTHONDONTWRITEBYTECODE="1")
    env.pop("PYTEST_ADDOPTS", None)
    result = _make(
        target,
        "PACKAGE=bijux-pollenomics",
        f"ROOT_CHECK_VENV={Path(sys.executable).parent.parent}",
        f"ROOT_CHECK_PYTHON={sys.executable}",
        "ROOT_CHECK_ENV_PREREQS=",
        "ROOT_CHECK_ENV_COMMAND=true",
        "ROOT_CLEAN_ROOT_ARTIFACTS_COMMAND=true",
        f"TEST_PATHS={fixture}",
        f"TEST_GENERATED_ARTIFACTS_PATH={fixture}",
        f"TEST_ARTIFACTS_DIR={tmp_path / 'results'}",
        "ENABLE_BENCH=0",
        "PYTEST_COV_FLAGS=",
        env=env,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    rows = [json.loads(line) for line in output.read_text().splitlines()]
    assert sorted(item["label"] for item in rows) == ["generated", "ordinary", "slow"]
    assert all(float(item["timeout"]) == 0 for item in rows)
    expected_duration = 0 if target == "test-all-plus-run-time" else None
    assert all(item["durations"] == expected_duration for item in rows)


@pytest.mark.parametrize(
    ("package", "selection"),
    [
        ("bijux-pollenomics", "not slow and not generated_artifacts"),
        ("bijux-pollenomics-lra", "not live_r"),
    ],
)
def test_fast_unit_lane_keeps_its_selector(package: str, selection: str) -> None:
    result = _make(
        "-n",
        "-C",
        str(ROOT / "packages" / package),
        "-f",
        str(ROOT / "makes" / "packages" / f"{package}.mk"),
        f"MONOREPO_ROOT={ROOT}",
        f"PROJECT_DIR={ROOT / 'packages' / package}",
        "test-unit",
    )
    assert result.returncode == 0, result.stderr
    assert f'-m "{selection}"' in result.stdout


def test_disabling_ini_addopts_keeps_explicit_root_cache_inside_artifacts(
    tmp_path: Path,
) -> None:
    (tmp_path / "cache_probe.py").write_text(
        "def pytest_sessionstart(session):\n    print('PROBE_CACHE=' + str(session.config.cache._cachedir))\n"
    )
    (tmp_path / "test_probe.py").write_text("def test_probe(): pass\n")
    env = os.environ.copy()
    env.update(
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
        PYTHONPATH=str(tmp_path),
        PYTHONDONTWRITEBYTECODE="1",
    )
    env.pop("PYTEST_ADDOPTS", None)
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "--rootdir",
            str(ROOT),
            "-c",
            str(ROOT / "configs/pytest.ini"),
            "-o",
            "addopts=",
            "-p",
            "cache_probe",
            "--collect-only",
            "-s",
            str(tmp_path / "test_probe.py"),
        ],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert f"PROBE_CACHE={ROOT / 'artifacts/root/pytest-cache'}" in result.stdout
