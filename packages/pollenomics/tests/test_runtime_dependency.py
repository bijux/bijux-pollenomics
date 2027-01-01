"""A missing runtime and its missing transitive dependencies are distinct."""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.parametrize(
    ("missing", "expected"),
    [
        (
            "bijux_pollenomics",
            "pollenomics requires the bijux-pollenomics runtime distribution",
        ),
        ("numpy", "sentinel transitive dependency"),
    ],
)
def test_missing_dependency_reports_its_actual_owner(
    missing: str, expected: str
) -> None:
    source = Path(__file__).resolve().parents[1] / "src"
    code = """
from importlib.abc import MetaPathFinder
import sys
sys.path.insert(0, sys.argv[1])
class RefuseRuntime(MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname == 'bijux_pollenomics':
            raise ModuleNotFoundError('sentinel transitive dependency', name=sys.argv[2])
        return None
sys.meta_path.insert(0, RefuseRuntime())
try:
    import pollenomics
except ModuleNotFoundError as error:
    assert error.name == sys.argv[2]
    assert str(error) == sys.argv[3]
else:
    raise AssertionError('missing dependency was accepted')
"""
    result = subprocess.run(
        [sys.executable, "-I", "-c", code, str(source), missing, expected],
        capture_output=True,
        check=False,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
