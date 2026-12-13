"""Keep release version admission observations on their owned CI route."""

from pathlib import Path
from xml.etree import ElementTree

import pytest
import yaml

from bijux_pollenomics_dev.ci.release_test_observations import (
    _REQUIRED,
    validate_release_observations,
)

_ROOT = Path(__file__).resolve().parents[4]
_WORKFLOW = ".github/workflows/release-version-ownership.yml"


def test_release_route_selects_ownership_and_validator() -> None:
    workflow = yaml.load((_ROOT / _WORKFLOW).read_text(), Loader=yaml.BaseLoader)
    paths = set(workflow["on"]["pull_request"]["paths"])
    assert {
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/release/**",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/__init__.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/ci/__init__.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/trusted_process.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/ci/release_test_observations.py",
        "packages/bijux-pollenomics-dev/tests/test_release_version_ownership.py",
        "packages/bijux-pollenomics-dev/tests/test_release_guards.py",
        "packages/bijux-pollenomics-dev/tests/ci/test_release_version_route.py",
        "packages/bijux-pollenomics-dev/tests/__init__.py",
        "packages/bijux-pollenomics-dev/tests/ci/__init__.py",
        "packages/bijux-pollenomics/hatch_build.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/architecture/workspace_metadata.py",
        "packages/bijux-pollenomics/pyproject.toml",
        "packages/bijux-pollenomics-lra/pyproject.toml",
        "packages/pollenomics/pyproject.toml",
        "packages/bijux-pollenomics-dev/pyproject.toml",
        "packages/bijux-pollenomics/README.md",
        "packages/bijux-pollenomics/LICENSE",
        "packages/bijux-pollenomics/NOTICE",
        "packages/bijux-pollenomics-lra/README.md",
        "packages/bijux-pollenomics-lra/LICENSE",
        "packages/bijux-pollenomics-lra/NOTICE",
        "packages/bijux-pollenomics-dev/README.md",
        "packages/bijux-pollenomics-dev/LICENSE",
        "packages/bijux-pollenomics-dev/NOTICE",
        _WORKFLOW,
    } <= paths
    steps = workflow["jobs"]["release-version-ownership"]["steps"]
    commands = "\n".join(step.get("run", "") for step in steps)
    assert (
        "packages/bijux-pollenomics-dev/tests/test_release_version_ownership.py"
        in commands
    )
    assert '--rootdir="$GITHUB_WORKSPACE"' in commands
    assert "bijux_pollenomics_dev.ci.release_test_observations" in commands


def test_release_observations_refuse_missing_duplicate_and_nonpassing(
    tmp_path: Path,
) -> None:
    report = tmp_path / "results.xml"
    root = ElementTree.Element("testsuite")
    for module, name in _REQUIRED:
        ElementTree.SubElement(root, "testcase", classname=module, name=name)

    def check() -> None:
        ElementTree.ElementTree(root).write(report)
        validate_release_observations(report)

    check()
    first = root[0]
    root.remove(first)
    with pytest.raises(ValueError, match="did not pass"):
        check()
    root.append(first)
    root.append(
        ElementTree.Element("testcase", classname=_REQUIRED[0][0], name=_REQUIRED[0][1])
    )
    with pytest.raises(ValueError, match="did not pass"):
        check()
    root.remove(root[-1])
    for status in ("skipped", "failure", "error"):
        child = ElementTree.SubElement(first, status)
        with pytest.raises(ValueError, match="did not pass"):
            check()
        first.remove(child)
    report.write_text("<broken", encoding="utf-8")
    with pytest.raises(ValueError, match="missing or invalid"):
        validate_release_observations(report)
