"""Method-specific input capture does not require its sibling workflow."""

import subprocess
import sys

import pytest


@pytest.mark.parametrize(
    ("module", "blocked"),
    [
        ("love_input_capture", "reveals_input_capture"),
        ("reveals_input_capture", "love_input_capture"),
    ],
)
def test_each_capture_imports_without_its_sibling(module: str, blocked: str) -> None:
    script = (
        "import importlib, sys; import bijux_pollenomics_lra; "
        f"sys.modules.pop('bijux_pollenomics_lra.workflows.{module}', None); "
        f"sys.modules['bijux_pollenomics_lra.workflows.{blocked}'] = None; "
        f"importlib.import_module('bijux_pollenomics_lra.workflows.{module}')"
    )
    result = subprocess.run(
        [sys.executable, "-B", "-c", script],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 0, result.stderr
