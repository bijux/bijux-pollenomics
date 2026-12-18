"""Keep spatial joint-law and source-contract regressions on their CI route."""

from fnmatch import fnmatchcase
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[4]
WORKFLOW = ".github/workflows/spatial-uncertainty.yml"
TESTS = (
    "packages/bijux-pollenomics-lra/tests/unit/reconstruction/test_love_covariance_admission.py",
    "packages/bijux-pollenomics/tests/unit/core/test_json_output.py",
    "packages/bijux-pollenomics/tests/unit/analysis/lra_validation/test_spatial/test_uncertainty.py",
    "packages/bijux-pollenomics/tests/unit/analysis/lra_validation/test_spatial/test_law_identity.py",
    "packages/bijux-pollenomics/tests/unit/analysis/lra_validation/test_spatial/test_joint_population.py",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/uncertainty/test_product_spatial_handoff.py",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/uncertainty/test_spatial_producer_evidence.py",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/uncertainty/test_contracts.py",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/uncertainty/test_statistics.py",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/uncertainty/test_reading.py",
    "packages/bijux-pollenomics-dev/tests/ci/test_spatial_uncertainty_workflow.py",
)


def test_spatial_uncertainty_route_and_consumers() -> None:
    document = yaml.load((ROOT / WORKFLOW).read_text(), Loader=yaml.BaseLoader)
    paths = document["on"]["pull_request"]["paths"]
    for changed in (
        "packages/bijux-pollenomics/src/bijux_pollenomics/__init__.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/core/owned_tree.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/core/filesystem/regular_inputs.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra/engine/errors.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra/uncertainty/contracts.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra/uncertainty/projection.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra/uncertainty/reading.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra/uncertainty/statistics.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra_validation/contracts.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra_validation/prediction.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra_validation/splits.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra_validation/spatial/uncertainty/contracts.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra_validation/spatial/uncertainty/workflow.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra_validation/spatial/uncertainty/effective_inputs.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra_validation/spatial/uncertainty/producer_evidence.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra_validation/spatial/model.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/workflows/paired.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/composition.py",
        "packages/bijux-pollenomics-lra/tests/conftest.py",
        "packages/bijux-pollenomics-lra/tests/unit/conftest.py",
        "packages/bijux-pollenomics/tests/conftest.py",
        "packages/bijux-pollenomics/tests/unit/conftest.py",
        "packages/bijux-pollenomics/tests/unit/analysis/lra/support.py",
        "packages/bijux-pollenomics-dev/tests/conftest.py",
        "packages/bijux-pollenomics-dev/tests/ci/conftest.py",
        "packages/bijux-pollenomics/pyproject.toml",
        "packages/bijux-pollenomics-lra/pyproject.toml",
        "packages/bijux-pollenomics-dev/pyproject.toml",
        "configs/pytest.ini",
        "pyproject.toml",
        "uv.lock",
        WORKFLOW,
        *TESTS,
    ):
        assert any(fnmatchcase(changed, pattern) for pattern in paths), changed
    assert document["permissions"] == {"contents": "read"}
    job = document["jobs"]["spatial-uncertainty"]
    steps = job["steps"]
    install = next(
        step for step in steps if step.get("name") == "Install locked test dependencies"
    )
    assert "uv sync --frozen" in install["run"]
    command = next(
        step["run"]
        for step in steps
        if step.get("name") == "Check spatial uncertainty and source contracts"
    )
    assert all(path in command for path in TESTS)
    assert "-m pytest" in command and "--basetemp=artifacts/" in command
    assert 'test "$(git rev-parse HEAD)" = "$GITHUB_SHA"' in command
