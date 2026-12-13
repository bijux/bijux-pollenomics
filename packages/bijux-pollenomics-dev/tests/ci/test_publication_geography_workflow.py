"""Keep publication geography checks on their owned, fast workflow."""

from fnmatch import fnmatchcase
from pathlib import Path

import pytest
import yaml

from bijux_pollenomics_dev.ci.formal.gate import validate_checker_results

ROOT = Path(__file__).resolve().parents[4]


def test_publication_geography_workflow_routes_and_requires_observations(
    tmp_path: Path,
) -> None:
    workflow = ROOT / ".github/workflows/publication-geography.yml"
    document = yaml.load(workflow.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    paths = document["on"]["pull_request"]["paths"]
    for changed in (
        "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/geography.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/bundles/published_reports.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/governance/audit_catalogs/__init__.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/config.py",
        "packages/bijux-pollenomics/tests/unit/reporting/atlas/test_geography_parent_containment.py",
        "packages/bijux-pollenomics/tests/unit/reporting/atlas/conftest.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/ci/formal/gate.py",
        "packages/bijux-pollenomics-dev/tests/ci/test_publication_geography_workflow.py",
        ".github/workflows/publication-geography.yml",
    ):
        assert any(fnmatchcase(changed, pattern) for pattern in paths), changed
    steps = document["jobs"]["geography"]["steps"]
    command = next(
        step["run"]
        for step in steps
        if step.get("name") == "Check geography and required observations"
    )
    assert "test_geography_parent_containment.py" in command
    assert "test_publication_geography_workflow.py" in command
    assert "validate_checker_results" in command
    for name in (
        "test_geography_plan_preserves_scope_containment",
        "test_geography_plan_refuses_missing_cyclic_and_noncontaining_parents",
        "test_partition_planning_refuses_a_missing_parent_before_generation",
        "test_nordic_subset_row_checks_actual_report_membership",
        "test_publication_geography_workflow_routes_and_requires_observations",
    ):
        assert name in command
    report = tmp_path / "required.xml"
    required = (("example", "test_required"),)
    for body in (
        "",
        '<testcase classname="example" name="test_required"><skipped/></testcase>',
    ):
        report.write_text(
            f"<testsuites><testsuite>{body}</testsuite></testsuites>", encoding="utf-8"
        )
        with pytest.raises(ValueError, match="checker"):
            validate_checker_results(report, required)
