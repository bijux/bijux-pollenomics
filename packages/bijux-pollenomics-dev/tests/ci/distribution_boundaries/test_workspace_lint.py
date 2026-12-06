"""Exercise both existing workspace audits through their developer entry point."""

from pathlib import Path
import sys

import pytest

from bijux_pollenomics.architecture.workspace_metadata import workspace_ownerships
from bijux_pollenomics_dev.ci.distribution_boundaries.__main__ import main

REPOSITORY = Path(__file__).resolve().parents[5]


def _workspace(root: Path) -> Path:
    (root / "pyproject.toml").write_bytes((REPOSITORY / "pyproject.toml").read_bytes())
    for owner in workspace_ownerships():
        package = root / "packages" / owner["distribution_name"]
        package.mkdir(parents=True)
        (package / "pyproject.toml").write_bytes(
            (
                REPOSITORY / "packages" / owner["distribution_name"] / "pyproject.toml"
            ).read_bytes()
        )
        source = package / "src" / owner["owner_package"]
        source.mkdir(parents=True)
        (source / "__init__.py").write_text('"""Fixture package."""\n')
    return root


def test_workspace_audits_refuse_forbidden_source_import(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _workspace(tmp_path)
    host = root / "packages/bijux-pollenomics/src/bijux_pollenomics/__init__.py"
    host.write_text("import bijux_pollenomics_lra\n")
    monkeypatch.setattr(
        sys, "argv", ["distribution_boundaries", "--workspace", str(root)]
    )
    assert main() == 1


def test_workspace_audits_run_both_checks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _workspace(tmp_path)
    monkeypatch.setattr(
        sys, "argv", ["distribution_boundaries", "--workspace", str(root)]
    )
    assert main() == 0
    assert (
        "0 forbidden imports, 0 eager cycles, 0 declared violations"
        in capsys.readouterr().out
    )

    host = root / "packages/bijux-pollenomics/pyproject.toml"
    host.write_text(
        host.read_text().replace(
            "dependencies = [\n", 'dependencies = [\n    "bijux-pollenomics-lra",\n', 1
        )
    )
    assert main() == 1
    assert "declared violations" in capsys.readouterr().out


def test_workspace_audits_refuse_eager_cycle(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _workspace(tmp_path)
    source = root / "packages/bijux-pollenomics/src/bijux_pollenomics"
    (source / "first.py").write_text("from . import third\n")
    (source / "second.py").write_text("from . import first\n")
    (source / "third.py").write_text("from . import second\n")
    monkeypatch.setattr(
        sys, "argv", ["distribution_boundaries", "--workspace", str(root)]
    )
    assert main() == 1
    output = capsys.readouterr().out
    assert "eager import cycle component:" in output
    assert " -> " not in output
