"""Keep the full publication qualification independent of ordinary pull requests."""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[4]


def test_publication_qualification_is_manual_and_retains_verification() -> None:
    path = ROOT / ".github/workflows/documentation-qualification.yml"
    workflow = yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    assert set(workflow["on"]) == {"workflow_dispatch"}
    job = workflow["jobs"]["publication"]
    checkout = next(
        step
        for step in job["steps"]
        if step.get("uses", "").startswith("actions/checkout@")
    )
    assert checkout["with"]["ref"] == "${{ github.sha }}"
    build = next(
        step
        for step in job["steps"]
        if step.get("name") == "Build and verify accepted UI documentation"
    )
    assert "gh-docs-install gh-docs-build gh-docs-verify" in build["run"]
