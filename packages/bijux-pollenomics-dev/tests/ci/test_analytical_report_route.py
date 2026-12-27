"""Exercise actual installed-resource custody when its execution owners change."""

from fnmatch import fnmatchcase
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[4]
WORKFLOW = ".github/workflows/lra-exact-inputs.yml"


def test_analytical_report_route_binds_source_tests_and_real_wheels() -> None:
    workflow = yaml.load((ROOT / WORKFLOW).read_text(), Loader=yaml.BaseLoader)
    paths = workflow["on"]["pull_request"]["paths"]
    for changed in (
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/love/analytical_report/custody.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/love/analytical_report/computation.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/love/analytical_report/test_installed.py",
        "packages/bijux-pollenomics-dev/tests/ci/test_analytical_report_route.py",
        "reports/science/analytical-love-ring-sensitivity/replay.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/resources/data/LOVEexamplePollen.json",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/analytical.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/core/filesystem/owned_writes.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/core/owned_tree.py",
        "packages/bijux-pollenomics-dev/pyproject.toml",
        "uv.lock",
        WORKFLOW,
    ):
        assert any(fnmatchcase(changed, pattern) for pattern in paths), changed
    job = workflow["jobs"]["analytical-report"]
    assert job["timeout-minutes"] == "5"
    assert (
        "dependabot[bot]" in job["if"]
        and "automation/dependency-lock-refresh" in job["if"]
    )
    step = job["steps"][-1]
    assert step["env"]["UV_CACHE_DIR"].startswith("${{ github.workspace }}/artifacts/")
    assert step["env"]["UV_PROJECT_ENVIRONMENT"].startswith(
        "${{ github.workspace }}/artifacts/"
    )
    command = step["run"]
    assert (
        "uv sync --frozen --package bijux-pollenomics-dev --extra dev --no-default-groups"
        in command
    )
    assert "tests/source_completion/love/analytical_report " in command
    assert "tests/ci/test_analytical_report_route.py " in command
    assert "--basetemp=artifacts/analytical-report-tests" in command
