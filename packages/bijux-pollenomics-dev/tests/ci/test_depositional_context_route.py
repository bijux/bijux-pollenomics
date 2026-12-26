"""Keep the source-context controls on the explicit Parquet dependency route."""

from fnmatch import fnmatchcase
from pathlib import Path

import yaml


def test_context_route_collects_its_controls_separately_from_register_tests() -> None:
    root = Path(__file__).resolve().parents[4]
    workflow = yaml.load(
        (root / ".github/workflows/swedish-source-register.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    paths = workflow["on"]["pull_request"]["paths"]
    for changed in (
        "packages/bijux-pollenomics-dev/tests/source_completion/depositional_context/test_roles.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/depositional_context/test_sources.py",
        "packages/bijux-pollenomics-dev/tests/ci/test_depositional_context_route.py",
    ):
        assert any(fnmatchcase(changed, pattern) for pattern in paths)
    command = workflow["jobs"]["source-register"]["steps"][-1]["run"]
    lines = command.splitlines()
    assert any("--extra source-register" in line for line in lines)
    assert any("python -c 'import pyarrow'" in line for line in lines)
    controls = [line for line in lines if "python -m pytest" in line]
    context = [
        line for line in controls if "source_completion/depositional_context" in line
    ]
    assert len(context) == 1
    assert "source_completion/swedish_register" not in context[0]
    assert any("test_depositional_context_route.py" in line for line in controls)
