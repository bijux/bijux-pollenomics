"""Repository-owned release-gate specification construction."""

from __future__ import annotations

import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import tomllib

from ..release_evidence import ReleaseEvidenceError
from .catalog import _GATE_FIXED_INPUTS, _GATE_GLOBS, _GATE_TESTS
from .model import RecordedGateSpecification
from .producer import _runtime_identity
from .repository import _repository_root

_DOC_COUNT_SHARD_COUNT = 2
_DOC_COUNT_REDUCER_TIMEOUT_SECONDS = 120.0
_PYTEST_GATE_TIMEOUT_SECONDS = 540.0


_APPROVED_WORKSPACE_MEMBERS = (
    "bijux-pollenomics",
    "bijux-pollenomics-dev",
    "bijux-pollenomics-lra",
    "pollenomics",
)


def _source_pythonpath(root: Path) -> str:
    """Resolve the approved workspace membership in deterministic order."""
    try:
        workspace = tomllib.loads((root / "pyproject.toml").read_text())
        workspace_policy = workspace["tool"]["uv"]["workspace"]
        members = workspace_policy["members"]
        if workspace_policy.get("exclude", []) != []:
            raise ReleaseEvidenceError("workspace exclusions are not approved")
        if members != ["packages/*"]:
            raise ReleaseEvidenceError(
                "workspace member patterns differ from the approved set"
            )
        paths = sorted(path for path in root.glob(members[0]) if path.is_dir())
        names = tuple(path.name for path in paths)
        if names != _APPROVED_WORKSPACE_MEMBERS:
            raise ReleaseEvidenceError(
                "workspace membership differs from the approved set"
            )
        for path in paths:
            project = tomllib.loads((path / "pyproject.toml").read_text())
            if project["project"]["name"] != path.name or not (path / "src").is_dir():
                raise ReleaseEvidenceError("workspace source identity differs")
    except (OSError, KeyError, TypeError, tomllib.TOMLDecodeError) as error:
        raise ReleaseEvidenceError("workspace source membership is invalid") from error
    return os.pathsep.join(str(path / "src") for path in paths)


def _gate_test_path(name: str) -> str:
    """Resolve an approved unit or regression path without aliasing entries."""
    if not isinstance(name, str) or not name or "\\" in name or "\x00" in name:
        raise ReleaseEvidenceError("invalid recorded test path")
    prefix = "packages/bijux-pollenomics/tests/unit"
    if name.startswith("../regression/"):
        prefix = "packages/bijux-pollenomics/tests/regression"
        name = name[len("../regression/") :]
    if name.startswith("/") or any(part in {"", ".", ".."} for part in name.split("/")):
        raise ReleaseEvidenceError("invalid recorded test path")
    return str(PurePosixPath(prefix) / name)


def _head_revision(root: Path) -> str:
    """Return the exact commit identity bound into shard receipts."""
    try:
        completed = subprocess.run(  # nosec B603
            ("git", "-C", str(root), "rev-parse", "HEAD"),
            check=True,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            shell=False,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError) as error:
        raise ReleaseEvidenceError(
            "doc-count shard evidence requires an inspectable Git revision"
        ) from error
    revision = completed.stdout.strip()
    if len(revision) != 40 or any(
        character not in "0123456789abcdef" for character in revision
    ):
        raise ReleaseEvidenceError("doc-count shard revision is not a full Git commit")
    return revision


def _doc_count_specification(
    root: Path, *, inputs: set[str], artifacts_directory: str, junit_path: str
) -> RecordedGateSpecification:
    """Specify the exact reducer that attests complete doc-count shard execution."""
    from .temporary import temporary_paths

    python_path = root / "artifacts/root/check-venv/bin/python"
    receipt_root = root / "artifacts/execution-control/doc-count-shards"
    collection_plan = (
        root / "artifacts/execution-control/doc-count-plan/collection-plan.json"
    )
    argv = (
        str(python_path),
        "-m",
        "bijux_pollenomics_dev.ci.test_shards",
        "--receipt-root",
        str(receipt_root),
        "--count",
        str(_DOC_COUNT_SHARD_COUNT),
        "--revision",
        _head_revision(root),
        "--expected-universe-file",
        str(collection_plan),
        "--junit-output",
        str(root / junit_path),
    )
    node_path = shutil.which("node")
    path_parts = [str(root / "artifacts/root/check-venv/bin")]
    if node_path is not None:
        path_parts.append(str(Path(node_path).parent))
    path_parts.extend(("/usr/bin", "/bin"))
    temporary, _ = temporary_paths(root, artifacts_directory, "doc-counts")
    environment = {
        "PATH": ":".join(path_parts),
        "PYTHONPATH": _source_pythonpath(root),
        "PYTHONPYCACHEPREFIX": str(root / f"{artifacts_directory}/pycache/doc-counts"),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONIOENCODING": "utf-8",
        "LANG": "C",
        "LC_ALL": "C",
        "TMPDIR": str(temporary),
    }
    return RecordedGateSpecification(
        gate_id="doc-counts",
        required=True,
        argv=argv,
        environment=tuple(sorted(environment.items())),
        input_paths=tuple(sorted(inputs)),
        artifacts_directory=artifacts_directory,
        junit_path=junit_path,
        timeout_seconds=_DOC_COUNT_REDUCER_TIMEOUT_SECONDS,
        runtime_identity=_runtime_identity(str(python_path), node_path),
    )


def build_product_gate_specification(
    repository_root: Path, gate_id: str
) -> RecordedGateSpecification:
    """Return the repository-owned exact specification for a release gate."""
    from .temporary import temporary_paths

    root = _repository_root(repository_root)
    try:
        test_names = _GATE_TESTS[gate_id]
    except KeyError as error:
        raise ReleaseEvidenceError(
            f"unknown product verification gate: {gate_id}"
        ) from error
    tests = tuple(_gate_test_path(name) for name in test_names)
    inputs = set(_GATE_FIXED_INPUTS[gate_id])
    inputs.update(tests)
    for pattern in _GATE_GLOBS[gate_id]:
        inputs.update(path.relative_to(root).as_posix() for path in root.glob(pattern))
    artifacts_directory = "artifacts/release-verification/gates"
    junit_path = f"{artifacts_directory}/{gate_id}.junit.xml"
    if gate_id == "doc-counts":
        return _doc_count_specification(
            root,
            inputs=inputs,
            artifacts_directory=artifacts_directory,
            junit_path=junit_path,
        )
    pytest_path = root / "artifacts/root/check-venv/bin/pytest"
    temporary, basetemp = temporary_paths(root, artifacts_directory, gate_id)
    argv = (
        str(pytest_path),
        "--rootdir",
        str(root),
        "-c",
        str(root / "configs/pytest.ini"),
        "-q",
        "-o",
        f"cache_dir={root}/{artifacts_directory}/pytest-cache/{gate_id}",
        f"--junitxml={root}/{junit_path}",
        "--basetemp",
        str(basetemp),
        *tests,
    )
    node_path = shutil.which("node")
    path_parts = [str(root / "artifacts/root/check-venv/bin")]
    if node_path is not None:
        path_parts.append(str(Path(node_path).parent))
    path_parts.extend(("/usr/bin", "/bin"))
    environment = {
        "PATH": ":".join(path_parts),
        "PYTHONPATH": _source_pythonpath(root),
        "PYTHONPYCACHEPREFIX": str(root / f"{artifacts_directory}/pycache/{gate_id}"),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONIOENCODING": "utf-8",
        "HYPOTHESIS_DATABASE_DIRECTORY": str(
            root / f"{artifacts_directory}/hypothesis/{gate_id}"
        ),
        "LANG": "C",
        "LC_ALL": "C",
        "TMPDIR": str(temporary),
    }
    return RecordedGateSpecification(
        gate_id=gate_id,
        required=True,
        argv=argv,
        environment=tuple(sorted(environment.items())),
        input_paths=tuple(sorted(inputs)),
        artifacts_directory=artifacts_directory,
        junit_path=junit_path,
        timeout_seconds=_PYTEST_GATE_TIMEOUT_SECONDS,
        runtime_identity=_runtime_identity(str(pytest_path), node_path),
    )
