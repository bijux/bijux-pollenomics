"""Keep the full-download merge regressions on the hosted intake route."""

import shlex
from typing import Any, cast

import yaml

from tests.support.repository import REPOSITORY_ROOT


def test_native_identity_workflow_selects_site_merge_consumers() -> None:
    workflow = cast(
        dict[str, Any],
        yaml.load(
            (
                REPOSITORY_ROOT / ".github/workflows/neotoma-native-identity.yml"
            ).read_text(),
            Loader=yaml.BaseLoader,
        ),
    )
    paths = workflow["on"]["pull_request"]["paths"]
    assert (
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/neotoma/**"
        in paths
    )
    assert (
        "packages/bijux-pollenomics/tests/unit/collection/sources/neotoma/**" in paths
    )
    for route in (
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/spatial/**",
        "packages/bijux-pollenomics/src/bijux_pollenomics/core/geospatial/geojson.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/core/text.py",
    ):
        assert route in paths
    steps = workflow["jobs"]["native-identity"]["steps"]
    commands = [step["run"] for step in steps if "run" in step]
    pytest_lines = [
        line
        for command in commands
        for line in command.splitlines()
        if " -m pytest " in line
    ]
    assert len(pytest_lines) == 1
    selected = set(shlex.split(pytest_lines[0]))
    base = "packages/bijux-pollenomics/tests/unit/collection/sources/neotoma/site_inventory/"
    for name in (
        "test_sample_membership.py",
        "test_geography_reconciliation.py",
        "test_geography_workflow_route.py",
    ):
        assert base + name in selected
