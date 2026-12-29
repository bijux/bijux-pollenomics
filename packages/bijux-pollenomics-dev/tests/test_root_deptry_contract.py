from __future__ import annotations

from pathlib import Path
import tomllib
from typing import Any, cast

REPO_ROOT = Path(__file__).resolve().parents[3]


def _deptry_config() -> dict[str, Any]:
    with (REPO_ROOT / "configs" / "deptry.toml").open("rb") as handle:
        return tomllib.load(handle)


def test_root_deptry_configuration_uses_supported_dev_group_contract() -> None:
    deptry_config = cast(dict[str, object], _deptry_config()["tool"]["deptry"])

    assert deptry_config["optional_dependencies_dev_groups"] == ["dev"]
    assert "pep621_dev_dependency_groups" not in deptry_config
    assert deptry_config["ignore"] == ["DEP002", "DEP003"]
    assert deptry_config["extend_exclude"] == ["docs", "apis", "artifacts", "site"]


def test_engine_and_alias_scans_reject_undeclared_imports(tmp_path: Path) -> None:
    import os
    import subprocess
    import sys

    import pytest

    pytest.importorskip("deptry")
    for distribution in ("bijux-pollenomics-lra", "pollenomics"):
        project = tmp_path / distribution
        source = project / "src"
        source.mkdir(parents=True)
        (project / "pyproject.toml").write_bytes(
            (REPO_ROOT / "packages" / distribution / "pyproject.toml").read_bytes()
        )
        source_file = source / "probe.py"
        source_file.write_text("import absent_dependency_for_role_audit\n")
        environment = os.environ.copy()
        environment["PYTHONPATH"] = str(
            REPO_ROOT / "packages/bijux-pollenomics-dev/src"
        )
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "bijux_pollenomics_dev.quality.deptry_scan",
                "--config",
                str(REPO_ROOT / "configs/deptry.toml"),
                "--project-dir",
                str(project),
                "src",
            ],
            env=environment,
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode != 0
        output = result.stdout + result.stderr
        assert "DEP001" in output
        assert "absent_dependency_for_role_audit" in output
        module = (
            "bijux_pollenomics_lra"
            if distribution == "bijux-pollenomics-lra"
            else "bijux_pollenomics"
        )
        source_file.write_text(f"import {module}\n")
        accepted = subprocess.run(
            result.args, env=environment, capture_output=True, text=True, check=False
        )
        assert accepted.returncode == 0, accepted.stdout + accepted.stderr
