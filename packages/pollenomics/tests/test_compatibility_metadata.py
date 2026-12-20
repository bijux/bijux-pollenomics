"""Canonical metadata stays stable when compatibility modules are imported."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.parametrize("order", ("canonical", "alias"))
@pytest.mark.parametrize("sequence", ("forward", "reverse"))
def test_runtime_alias_preserves_canonical_metadata_in_fresh_process(
    order: str,
    sequence: str,
) -> None:
    repository = Path(__file__).resolve().parents[3]
    probe = Path(__file__).with_name("compatibility_metadata_probe.py")
    paths = (
        repository / "packages/pollenomics/src",
        repository / "packages/bijux-pollenomics/src",
    )
    result = subprocess.run(
        [sys.executable, "-B", str(probe), order, sequence],
        cwd=repository,
        env={
            **os.environ,
            "PYTHONPATH": os.pathsep.join(map(str, paths)),
            "PYTHONDONTWRITEBYTECODE": "1",
        },
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
