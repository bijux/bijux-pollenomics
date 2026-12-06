"""Run and reconcile a bounded REVEALS precision shard in developer lint."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from importlib.metadata import distribution
from importlib.util import find_spec
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from urllib.parse import unquote, urlsplit

from .__main__ import verify_receipts

TARGET = "packages/bijux-pollenomics-lra/tests/unit/reconstruction/test_reveals_pollen_precision.py"
TRACKED_INPUTS = (
    "packages/bijux-pollenomics-lra/src",
    "packages/bijux-pollenomics-lra/tests",
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/ci/test_shards",
    "configs/pytest.ini",
    "makes/packages/bijux-pollenomics-dev.mk",
)


def check_context(head: str, environment: Mapping[str, str]) -> str:
    """Use the checked-out SHA for CI and label local runs unattested."""
    if environment.get("GITHUB_ACTIONS") != "true":
        if environment.get("CI") == "true" or environment.get("GITHUB_EVENT_NAME"):
            raise ValueError("Required-shard CI identity is incomplete")
        return "local-unattested"
    if environment.get("GITHUB_EVENT_NAME") not in {
        "pull_request",
        "merge_group",
        "workflow_dispatch",
    }:
        raise ValueError("Unsupported required-shard event")
    if len(head) != 40 or environment.get("GITHUB_SHA") != head:
        raise ValueError("Required-shard checkout revision differs from CI revision")
    return head


def run_command(
    command: Sequence[str], root: Path, environment: Mapping[str, str], timeout: float
) -> None:
    """Run a bounded child without treating a timeout or nonzero exit as success."""
    subprocess.run(
        command, cwd=root, env=dict(environment), timeout=timeout, check=True
    )  # nosec B603


def check_installed_sources(source: Path, installed: Path) -> None:
    """Require the installed engine's complete Python source to match checkout."""

    def modules(directory: Path) -> dict[str, bytes]:
        if directory.is_symlink() or not directory.is_dir():
            raise ValueError("Required engine source directory is absent or unsafe")
        result = {}
        for path in directory.rglob("*.py"):
            if path.name == "_build_version.py":
                continue
            if path.is_symlink() or not path.is_file():
                raise ValueError("Required engine module is not a regular file")
            result[path.relative_to(directory).as_posix()] = path.read_bytes()
        return result

    expected = modules(source)
    if not expected or modules(installed) != expected:
        raise ValueError("Required installed engine differs from checkout sources")


def check_install(root: Path) -> None:
    """Bind editable developer tooling and the installed engine to this checkout."""
    expected_dev = (root / "packages/bijux-pollenomics-dev").resolve(strict=True)
    metadata = distribution("bijux-pollenomics-dev").read_text("direct_url.json")
    if metadata is None:
        raise ValueError(
            "Required editable workspace installation missing: bijux-pollenomics-dev"
        )
    direct = json.loads(metadata)
    url = urlsplit(direct.get("url", ""))
    dev = find_spec("bijux_pollenomics_dev")
    if (
        direct.get("dir_info") != {"editable": True}
        or url.scheme != "file"
        or url.netloc not in {"", "localhost"}
        or Path(unquote(url.path)).resolve() != expected_dev
        or dev is None
        or dev.origin is None
        or Path(dev.origin).resolve()
        != expected_dev / "src/bijux_pollenomics_dev/__init__.py"
    ):
        raise ValueError(
            "Required editable workspace installation differs: bijux-pollenomics-dev"
        )
    installed_dist = distribution("bijux-pollenomics-lra")
    engine = find_spec("bijux_pollenomics_lra")
    if engine is None or engine.origin is None:
        raise ValueError("Required installed engine is missing")
    installed = Path(engine.origin).resolve().parent
    records = installed_dist.files or []
    metadata = installed_dist.read_text("direct_url.json")
    direct_engine = json.loads(metadata) if metadata is not None else {}
    engine_url = urlsplit(direct_engine.get("url", ""))
    expected = (root / "packages/bijux-pollenomics-lra").resolve(strict=True)
    source_kind = direct_engine.get("dir_info")
    if (
        engine_url.scheme != "file"
        or engine_url.netloc not in {"", "localhost"}
        or Path(unquote(engine_url.path)).resolve() != expected
        or source_kind not in ({}, {"editable": True})
    ):
        raise ValueError("Required engine installation source differs from checkout")
    if source_kind == {"editable": True}:
        if installed != expected / "src/bijux_pollenomics_lra":
            raise ValueError("Required editable engine differs from checkout")
    else:
        init_record = next(
            (p for p in records if str(p) == "bijux_pollenomics_lra/__init__.py"), None
        )
        if (
            init_record is None
            or Path(str(installed_dist.locate_file(init_record))).resolve().parent
            != installed
        ):
            raise ValueError(
                "Required engine module does not belong to installed distribution"
            )
    check_installed_sources(
        root / "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra", installed
    )


def pytest_collection_finish() -> None:
    """Refuse a shard whose imported numerical module is not the installed one."""
    engine = find_spec("bijux_pollenomics_lra")
    regional = sys.modules.get("bijux_pollenomics_lra.reconstruction.regional")
    regional_file = getattr(regional, "__file__", None)
    if (
        engine is None
        or engine.origin is None
        or regional is None
        or not isinstance(regional_file, str)
        or Path(regional_file).resolve()
        != Path(engine.origin).resolve().parent / "reconstruction/regional.py"
    ):
        raise ValueError("Collected shard did not import the installed regional module")


def _head(root: Path) -> str:
    return subprocess.check_output(  # nosec B603 B607
        ["git", "rev-parse", "--verify", "HEAD^{commit}"],
        cwd=root,
        text=True,
        timeout=10,
    ).strip()


def _check_clean_inputs(root: Path) -> None:
    result = subprocess.run(  # nosec B603 B607
        ["git", "diff", "--quiet", "HEAD", "--", *TRACKED_INPUTS],
        cwd=root,
        timeout=10,
        check=False,
    )
    if result.returncode != 0:
        raise ValueError("Required-shard checkout inputs differ from its revision")


def main() -> None:
    """Run the same explicit shard for PRs, merge groups and local lint."""
    root = Path.cwd().resolve(strict=True)
    head = _head(root)
    revision = check_context(head, os.environ)
    check_install(root)
    if revision != "local-unattested":
        _check_clean_inputs(root)
    parent = root / "artifacts/bijux-pollenomics-dev/lint/required-reveals"
    parent.mkdir(parents=True, exist_ok=True)
    receipt_root = Path(tempfile.mkdtemp(prefix="run-", dir=parent))
    environment = dict(os.environ)
    for name in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS", "PYTHONPATH"):
        environment.pop(name, None)
    environment.update(
        GITHUB_SHA=revision,
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
        PYTHONDONTWRITEBYTECODE="1",
    )
    command = [
        sys.executable,
        "-B",
        "-m",
        "pytest",
        "--rootdir",
        str(root),
        "--noconftest",
        "-c",
        str(root / "configs/pytest.ini"),
        "-p",
        "pytest_timeout",
        "-p",
        "bijux_pollenomics_dev.ci.test_shards.plugin",
        "-p",
        "bijux_pollenomics_dev.ci.test_shards.required_reveals",
        "--bijux-shard-count=1",
        "--bijux-shard-index=0",
        "-q",
        "-o",
        "timeout=30",
        "-o",
        f"cache_dir={receipt_root / 'cache'}",
        "--basetemp",
        str(receipt_root / "pytest"),
        TARGET,
    ]
    plan = receipt_root / "plan.json"
    receipt = receipt_root / "execution/shard-receipt.json"
    run_command(
        [*command, "--collect-only", f"--bijux-shard-receipt={plan}"],
        root,
        environment,
        120,
    )
    run_command([*command, f"--bijux-shard-receipt={receipt}"], root, environment, 120)
    total = verify_receipts(
        [receipt], count=1, revision=revision, expected_universe_file=plan
    )
    check_install(root)
    if _head(root) != head:
        raise ValueError("Required-shard checkout changed during execution")
    if revision != "local-unattested":
        _check_clean_inputs(root)
    print(
        f"REVEALS precision shard: {total} executed at {revision}; receipts: {receipt_root}"
    )


if __name__ == "__main__":
    main()
