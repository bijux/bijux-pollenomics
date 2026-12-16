"""Keep animal chronology evidence and epoch controls on a hosted route."""

from fnmatch import fnmatchcase
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[4]
WORKFLOW = ".github/workflows/animal-chronology-evidence.yml"
TESTS = (
    "packages/bijux-pollenomics/tests/unit/adna/projects/sample_master/tables/test_horse_tip_age.py",
    "packages/bijux-pollenomics/tests/unit/adna/projects/sample_master/tables/test_horse_contextual_age.py",
    "packages/bijux-pollenomics/tests/unit/adna/projects/sample_master/tables/test_sheep_date_evidence.py",
    "packages/bijux-pollenomics/tests/unit/adna/projects/evidence/chronology/test_elapsed_age_evidence.py",
    "packages/bijux-pollenomics/tests/unit/adna/workflow/adna_normalization/test_dated_interval_evidence.py",
    "packages/bijux-pollenomics/tests/unit/adna/workflow/adna_normalization/test_source_bound_uncertainty.py",
    "packages/bijux-pollenomics-dev/tests/ci/test_animal_chronology_workflow.py",
)
SOURCES = {
    "BIJUX_HORSE_PANEL_SOURCE": "data/adna/governance/source_library/papers/10.1126-science.aao3297/supplementary/aao3297_tables15.xlsx",
    "BIJUX_HORSE_NATURE_SOURCE": "data/adna/governance/source_library/papers/10.1038-s41586-021-04018-9/supplementary/41586_2021_4018_MOESM5_ESM.xlsx",
    "BIJUX_SHEEP_SOURCE": "data/adna/governance/source_library/papers/10.1038-s42003-021-02794-8/supplementary/42003_2021_2794_MOESM4_ESM.zip",
}


def test_animal_chronology_workflow_routes_source_and_epoch_controls() -> None:
    document = yaml.load((ROOT / WORKFLOW).read_text(), Loader=yaml.BaseLoader)
    paths = document["on"]["pull_request"]["paths"]
    for changed in (
        *TESTS,
        *SOURCES.values(),
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/domain/chronology_epoch.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/core/files.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/core/tabular.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/__init__.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/config.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/workflow/normalization/chronology.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/projects/sample_master/tables/horse_panels.py",
        "packages/bijux-pollenomics/pyproject.toml",
        "packages/bijux-pollenomics-dev/pyproject.toml",
        "packages/bijux-pollenomics-lra/pyproject.toml",
        "packages/bijux-pollenomics/tests/conftest.py",
        "packages/bijux-pollenomics/tests/unit/conftest.py",
        "packages/bijux-pollenomics-dev/tests/conftest.py",
        "packages/bijux-pollenomics-dev/tests/ci/conftest.py",
        "configs/pytest.ini",
        "pyproject.toml",
        "uv.lock",
        WORKFLOW,
    ):
        assert any(fnmatchcase(changed, pattern) for pattern in paths), changed
    steps = document["jobs"]["animal-chronology"]["steps"]
    step = next(
        step
        for step in steps
        if step.get("name") == "Check source-bound and legacy chronology"
    )
    assert all(test in step["run"] for test in TESTS)
    assert {name: step["env"][name] for name in SOURCES} == SOURCES
    assert all((ROOT / path).is_file() for path in SOURCES.values())
