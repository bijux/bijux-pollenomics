"""Hosted source-correspondence workflow selects actual indicator controls."""

from fnmatch import fnmatchcase
from pathlib import Path

import yaml

from bijux_pollenomics_dev.landscape_history.landclim.indicators.inputs import (
    BASE_PATHS,
)
from bijux_pollenomics_dev.landscape_history.landclim.inputs import SOURCE_PATHS
from bijux_pollenomics_dev.landscape_history.landclim.source_correspondence import (
    PREDECESSOR_RECEIPT,
    SOURCE_MODULES,
)

ROOT = next(
    parent
    for parent in Path(__file__).resolve().parents
    if (parent / "configs").is_dir()
)


def test_indicator_source_inputs_and_tests_trigger_workflow() -> None:
    """Changes to the owner and each consumed input select the same test job."""
    workflow = yaml.load(
        (ROOT / ".github/workflows/landclim-edition-correspondence.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    paths = workflow["on"]["pull_request"]["paths"]
    source = "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim/indicators/workflow.py"
    selected = (
        "packages/bijux-pollenomics-dev/tests/landscape_history/landclim/indicators"
    )
    module_paths = []
    for module in SOURCE_MODULES:
        assert module.__file__ is not None
        module_paths.append(str(Path(module.__file__).resolve().relative_to(ROOT)))
    for path in (
        *module_paths,
        "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/modeled_context/contracts.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/modeled_context/metric_families.py",
        *SOURCE_PATHS,
        *BASE_PATHS,
        PREDECESSOR_RECEIPT,
        source,
        f"{selected}/test_source_correspondence.py",
        f"{selected}/test_workflow_route.py",
    ):
        assert any(fnmatchcase(path, pattern) for pattern in paths), path
    assert any(
        selected in step.get("run", "")
        for step in workflow["jobs"]["source-correspondence"]["steps"]
    )


def test_shared_binary_channel_is_selected() -> None:
    """The source owner and its exact controls run in the hosted source job."""
    workflow = yaml.load(
        (ROOT / ".github/workflows/landclim-edition-correspondence.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    paths = workflow["on"]["pull_request"]["paths"]
    owner = "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim/shared_channel/source.py"
    test = "packages/bijux-pollenomics-dev/tests/landscape_history/landclim/test_shared_binary_channel.py"
    for path in (owner, test, *SOURCE_PATHS, PREDECESSOR_RECEIPT):
        assert any(fnmatchcase(path, pattern) for pattern in paths), path
    assert any(
        test in step.get("run", "")
        for step in workflow["jobs"]["source-correspondence"]["steps"]
    )
