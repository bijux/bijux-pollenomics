"""Custody and execution of the pinned historical joint-age consumer."""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tarfile
import tempfile
import time
import xml.etree.ElementTree as ET

COMMIT = "49db7e22a8c154100242d2b957ca42197fd2085f"
CONTENT_SHA256 = "5a02979d3ad7294f7aac8593cc470e9bd8361c62108020d4806921b2076116fd"
FILE_COUNT = 3723
TOTAL_BYTES = 33076931
ARCHIVE_LIMIT = 20_000_000
PATHS = (
    "packages/bijux-pollenomics/src",
    "packages/bijux-pollenomics-dev/src",
    "packages/bijux-pollenomics-lra/src",
    "packages/bijux-pollenomics-dev/tests/lra_validation/joint_age_scenarios/test_source.py",
    "docs/report/synthetic-validation/propagation",
)
TEST_PATH = PATHS[3]
CHECKER_TESTS = frozenset(
    {
        "test_finite_checker_boundaries_and_unshared_middle",
        "test_synthetic_source_joint_scenarios_with_compiled_checker",
    }
)


def _files(root: Path) -> list[Path]:
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Historical source root is missing or linked")
    result: list[Path] = []
    for name in PATHS:
        path = root
        for component in PurePosixPath(name).parts:
            path /= component
            if path.is_symlink():
                raise ValueError("Historical source path is linked")
        if path.is_file():
            result.append(path)
            continue
        if not path.is_dir():
            raise ValueError("Historical source path is missing")
        for folder, dirs, files in os.walk(path, followlinks=False):
            for entry in (*dirs, *files):
                if (Path(folder) / entry).is_symlink():
                    raise ValueError("Historical source contains a link")
            result.extend(Path(folder) / entry for entry in files)
    return sorted(result, key=lambda path: path.relative_to(root).as_posix())


def verify(root: Path) -> None:
    """Bind every retained pathname and byte to the reviewed source tree."""
    digest = hashlib.sha256()
    total = 0
    files = _files(root)
    if len(files) != FILE_COUNT:
        raise ValueError("Historical source file count changed")
    expected = {path.relative_to(root).as_posix() for path in files}
    actual: set[str] = set()
    for folder, dirs, names in os.walk(root, followlinks=False):
        if Path(folder) == root and ".git" in dirs:
            dirs.remove(".git")
        for name in (*dirs, *names):
            if (Path(folder) / name).is_symlink():
                raise ValueError("Historical source contains a link")
        actual.update(
            (Path(folder) / name).relative_to(root).as_posix() for name in names
        )
    if actual != expected:
        raise ValueError("Historical source contains unexpected files")
    for path in files:
        if not path.resolve(strict=True).is_relative_to(root.resolve(strict=True)):
            raise ValueError("Historical source escapes its root")
        data = path.read_bytes()
        total += len(data)
        if total > TOTAL_BYTES:
            raise ValueError("Historical source exceeds its size bound")
        encoded_name = path.relative_to(root).as_posix().encode()
        digest.update(len(encoded_name).to_bytes(4, "big") + encoded_name)
        digest.update(len(data).to_bytes(8, "big") + hashlib.sha256(data).digest())
    if total != TOTAL_BYTES or digest.hexdigest() != CONTENT_SHA256:
        raise ValueError("Historical source content identity changed")


def create(root: Path, archive: Path) -> None:
    """Package the selected content only from the exact historical commit."""
    head = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "HEAD"],
        check=True,
        text=True,
        capture_output=True,
    ).stdout.strip()
    if head != COMMIT:
        raise ValueError("Historical source commit changed")
    verify(root)
    with archive.open("xb") as output, tarfile.open(fileobj=output, mode="w:gz") as tar:
        for path in _files(root):
            info = tarfile.TarInfo(path.relative_to(root).as_posix())
            info.size = path.stat().st_size
            info.mode = 0o644
            with path.open("rb") as content:
                tar.addfile(info, content)
    verify(root)
    if archive.stat().st_size > ARCHIVE_LIMIT:
        raise ValueError("Historical archive exceeds its size bound")


def extract(archive: Path, target: Path) -> None:
    """Extract only bounded regular files, then authenticate the complete set."""
    if archive.is_symlink() or archive.stat().st_size > ARCHIVE_LIMIT:
        raise ValueError("Historical archive is linked or too large")
    if target.exists() or target.is_symlink():
        raise ValueError("Historical extraction target already exists")
    target.mkdir(mode=0o700, parents=False)
    seen: set[str] = set()
    total = 0
    with tarfile.open(archive, mode="r:gz") as tar:
        for member in tar:
            name = member.name
            pure = PurePosixPath(name)
            if (
                not member.isfile()
                or pure.is_absolute()
                or ".." in pure.parts
                or str(pure) != name
                or name in seen
                or len(name) > 1024
            ):
                raise ValueError("Historical archive contains an unsafe entry")
            if not any(name == path or name.startswith(path + "/") for path in PATHS):
                raise ValueError("Historical archive contains an unexpected path")
            seen.add(name)
            total += member.size
            if len(seen) > FILE_COUNT or total > TOTAL_BYTES:
                raise ValueError("Historical archive exceeds its content bound")
            destination = target / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            source = tar.extractfile(member)
            if source is None:
                raise ValueError("Historical archive member has no content")
            with destination.open("xb") as output:
                remaining = member.size
                while remaining:
                    block = source.read(min(remaining, 1 << 20))
                    if not block:
                        raise ValueError("Historical archive member is truncated")
                    output.write(block)
                    remaining -= len(block)
    verify(target)


def _local_source(repository: Path) -> Path:
    """Acquire one isolated source tree when no hosted capsule is supplied."""
    artifacts = repository / "artifacts"
    artifacts.mkdir(exist_ok=True)
    target = artifacts / "historical-joint-age-source-local"
    lock = artifacts / "historical-joint-age-source.lock"
    descriptor = os.open(lock, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        deadline = time.monotonic() + 120
        while True:
            try:
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise TimeoutError(
                        "Historical source acquisition is locked"
                    ) from None
                time.sleep(0.1)
        if target.exists() or target.is_symlink():
            verify(target)
            return target
        env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
        with tempfile.TemporaryDirectory(
            prefix="historical-source-", dir=artifacts
        ) as tmp:
            clone = Path(tmp) / "checkout"
            commands = (
                [
                    "gh",
                    "repo",
                    "clone",
                    "bijux/bijux-pollenomics",
                    str(clone),
                    "--",
                    "--filter=blob:none",
                    "--depth=1",
                    "--no-checkout",
                ],
                [
                    "git",
                    "-C",
                    str(clone),
                    "-c",
                    "credential.helper=!gh auth git-credential",
                    "fetch",
                    "--depth=1",
                    "--filter=blob:none",
                    "origin",
                    COMMIT,
                ],
                [
                    "git",
                    "-C",
                    str(clone),
                    "update-ref",
                    "--no-deref",
                    "HEAD",
                    "FETCH_HEAD",
                ],
                ["git", "-C", str(clone), "sparse-checkout", "init", "--no-cone"],
                [
                    "git",
                    "-C",
                    str(clone),
                    "sparse-checkout",
                    "set",
                    "--no-cone",
                    *(
                        f"/{path}" + ("/" if path != TEST_PATH else "")
                        for path in PATHS
                    ),
                ],
                [
                    "git",
                    "-C",
                    str(clone),
                    "-c",
                    "credential.helper=!gh auth git-credential",
                    "read-tree",
                    "-mu",
                    "HEAD",
                ],
            )
            for command in commands:
                result = subprocess.run(
                    command,
                    env=env,
                    text=True,
                    capture_output=True,
                    timeout=120,
                    check=False,
                )
                if result.returncode != 0:
                    raise RuntimeError(
                        "Historical source acquisition failed: " + result.stderr[-2000:]
                    )
            head = subprocess.check_output(
                ["git", "-C", str(clone), "rev-parse", "HEAD"], text=True
            ).strip()
            if head != COMMIT:
                raise ValueError("Historical source commit changed")
            verify(clone)
            clone.rename(target)
        return target
    finally:
        os.close(descriptor)


def _check_owner(repository: Path) -> None:
    expected = (
        repository
        / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/ci/formal/historical_joint_age.py"
    )
    if Path(__file__).resolve() != expected.resolve():
        raise ValueError("Historical custody owner belongs to another checkout")


def run_test(name: str, repository: Path) -> None:
    """Run one unchanged historical test and propagate failures and skips."""
    _check_owner(repository)
    root_value = os.environ.get("BIJUX_LRA_HISTORICAL_ROOT")
    root = Path(root_value) if root_value else _local_source(repository)
    if not root.resolve(strict=True).is_relative_to(
        (repository / "artifacts").resolve()
    ):
        raise ValueError("Historical source must be within repository artifacts")
    verify(root)
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("PYTHON", "PYTEST_"))
    }
    env["PYTHONPATH"] = os.pathsep.join(str(root / path) for path in PATHS[:3])
    env["PYTHONNOUSERSITE"] = "1"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    with tempfile.TemporaryDirectory(
        prefix="historical-joint-age-", dir=repository / "artifacts"
    ) as tmp:
        report = Path(tmp) / "junit.xml"
        observation = Path(tmp) / "checker-observation.json"
        plugin_source = Path(__file__).with_name("historical_checker_plugin.py")
        plugin_bytes = b""
        plugin_args: list[str] = []
        checker = ""
        if name in CHECKER_TESTS:
            checker = env.get("BIJUX_LRA_JOINT_AGE_SCENARIO_CHECKER", "")
            if (
                not checker
                or not Path(checker).is_absolute()
                or str(Path(checker).resolve()) != checker
            ):
                raise ValueError("Historical checker must be an absolute resolved path")
            if plugin_source.is_symlink():
                raise ValueError("Historical checker observer is linked")
            plugin_bytes = plugin_source.read_bytes()
            (Path(tmp) / "bijux_historical_checker.py").write_bytes(plugin_bytes)
            env["PYTHONPATH"] = tmp + os.pathsep + env["PYTHONPATH"]
            env["BIJUX_HISTORICAL_CHECKER_TEST"] = name
            env["BIJUX_HISTORICAL_CHECKER_RECEIPT"] = str(observation)
            plugin_args = ["-p", "bijux_historical_checker"]
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "-q",
                "-c",
                os.devnull,
                "--noconftest",
                "-p",
                "no:cacheprovider",
                *plugin_args,
                f"--junitxml={report}",
                f"{root / TEST_PATH}::{name}",
            ],
            cwd=root,
            env=env,
            text=True,
            capture_output=True,
            timeout=180,
            check=False,
        )
        if result.returncode != 0:
            raise AssertionError(
                f"Historical test failed: {result.stdout[-4000:]} {result.stderr[-4000:]}"
            )
        xml = ET.parse(report).getroot()
        cases = list(xml.iter("testcase"))
        if len(cases) != 1 or cases[0].get("name") != name or list(cases[0]):
            raise AssertionError(
                "Historical test was missing, skipped, or did not pass"
            )
        if name in CHECKER_TESTS:
            if (
                plugin_source.read_bytes() != plugin_bytes
                or (Path(tmp) / "bijux_historical_checker.py").read_bytes()
                != plugin_bytes
                or observation.is_symlink()
            ):
                raise ValueError("Historical checker observer changed during execution")
            if not observation.is_file() or observation.stat().st_size > 4096:
                raise AssertionError("Historical checker observation is missing")
            receipt = {"test": name, "checker": checker, "direct_process_started": True}
            if observation.read_bytes() != json.dumps(receipt, sort_keys=True).encode():
                raise AssertionError("Historical checker observation differs")
    verify(root)


def main() -> None:
    """Create or authenticate a bounded historical source capsule."""
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=("create", "extract"))
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    if args.operation == "create":
        create(args.source, args.target)
    else:
        extract(args.source, args.target)


if __name__ == "__main__":
    main()
