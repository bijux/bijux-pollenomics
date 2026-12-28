"""Keep cereal observability controls on their own bounded dependency route."""

from fnmatch import fnmatchcase
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[4]
WORKFLOW = ".github/workflows/swedish-cereal-observability.yml"
DEV = "packages/bijux-pollenomics-dev/"


def test_cereal_observability_route_executes_source_and_reader_controls() -> None:
    workflow = yaml.load((ROOT / WORKFLOW).read_text(), Loader=yaml.BaseLoader)
    paths = workflow["on"]["pull_request"]["paths"]
    for changed in (
        DEV
        + "src/bijux_pollenomics_dev/source_completion/neotoma/cereal_observability/publication.py",
        DEV + "tests/source_completion/neotoma/cereal_observability/test_bundle.py",
        DEV
        + "src/bijux_pollenomics_dev/source_completion/swedish_source_use/purposes.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/core/filesystem/anchors.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/source_use/decisions.py",
        DEV + "tests/ci/test_swedish_cereal_observability_route.py",
        DEV
        + "src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/observed_profiles/endpoints.py",
        DEV + "pyproject.toml",
        "configs/pytest.ini",
        "uv.lock",
        WORKFLOW,
    ):
        assert any(fnmatchcase(changed, pattern) for pattern in paths), changed
    assert workflow["permissions"] == {"contents": "read"}
    assert set(workflow["jobs"]) == {"cereal-observability"}
    job = workflow["jobs"]["cereal-observability"]
    assert job["runs-on"] == "ubuntu-24.04"
    assert job["timeout-minutes"] == "5"
    assert "unverified dependency / " in job["name"]
    assert "dependabot[bot]" in job["if"]
    assert "automation/dependency-lock-refresh" in job["if"]
    assert [step["uses"] for step in job["steps"][:3]] == [
        "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1",
        "actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0",
        "astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951",
    ]
    step = job["steps"][-1]
    assert step["env"]["UV_PROJECT_ENVIRONMENT"].startswith(
        "${{ github.workspace }}/artifacts/"
    )
    assert step["env"]["UV_CACHE_DIR"].startswith("${{ github.workspace }}/artifacts/")
    command = step["run"]
    assert 'test "$(git rev-parse HEAD)" = "$GITHUB_SHA"' in command
    for option in (
        "--frozen",
        "--extra dev",
        "--extra source-register",
        "--extra cereal-observability",
        "--no-default-groups",
        "--python 3.11",
    ):
        assert option in command
    assert "uv run --no-sync python -m pytest" in command
    assert DEV + "tests/source_completion/neotoma/cereal_observability" in command
    assert DEV + "tests/ci/test_swedish_cereal_observability_route.py" in command
