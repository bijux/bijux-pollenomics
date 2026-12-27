"""Keep recovery controls on their bounded source-qualified CI route."""

from fnmatch import fnmatchcase
from pathlib import Path

import yaml


def test_recovery_workflow_runs_its_tests_for_owned_changes() -> None:
    root = Path(__file__).resolve().parents[5]
    workflow = yaml.load(
        (root / ".github/workflows/swedish-whole-site-recovery.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    paths = workflow["on"]["pull_request"]["paths"]
    for changed in (
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/swedish_whole_site_recovery/publication.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/swedish_whole_site_recovery/test_records.py",
        ".github/workflows/swedish-whole-site-recovery.yml",
    ):
        assert any(fnmatchcase(changed, pattern) for pattern in paths)
    command = workflow["jobs"]["recovery"]["steps"][-1]["run"]
    assert "--extra source-register" in command
    assert "tests/source_completion/swedish_whole_site_recovery" in command
    assert "--basetemp=artifacts/whole-site-recovery-tests" in command
