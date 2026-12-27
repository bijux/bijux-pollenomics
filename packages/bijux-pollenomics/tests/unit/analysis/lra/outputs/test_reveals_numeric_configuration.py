"""Saved REVEALS settings follow the host's JSON scalar contract."""

from __future__ import annotations

import subprocess
import sys
from typing import Any

import pytest

from bijux_pollenomics.analysis.lra.engine.configuration_scalars import (
    reveals_cutoff,
    reveals_iterations,
)
from bijux_pollenomics.analysis.lra.outputs.reveals_execution_contract import (
    validate_reveals_execution,
)


@pytest.mark.parametrize("value", [1000, 1000.0, "1000.0", " 1e3 ", ["1000"], [[1000]]])
def test_cutoff_uses_the_represented_positive_binary64(value: Any) -> None:
    assert reveals_cutoff(value) == 1000.0


@pytest.mark.parametrize("value", [1, 1.0, "1.0", "1e0", ["1"], [[1]]])
def test_iterations_are_exact_positive_integers(value: Any) -> None:
    assert reveals_iterations(value) == 1


@pytest.mark.parametrize("value", [True, False, "nan", "inf", "1e-999", 0, [], [1, 2]])
def test_invalid_cutoff_refuses(value: Any) -> None:
    with pytest.raises(ValueError):
        reveals_cutoff(value)


@pytest.mark.parametrize(
    "value", [True, False, "nan", "inf", "1.5", "1.00000000000000000001", 0, [], [1, 2]]
)
def test_invalid_iterations_refuse_without_rounding(value: Any) -> None:
    with pytest.raises(ValueError):
        reveals_iterations(value)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("region_cutoff_m", "1000.0"),
        ("region_cutoff_m", True),
        ("region_cutoff_m", 1001.0),
        ("iterations", "1"),
        ("iterations", True),
        ("iterations", 2),
    ],
)
def test_saved_effective_values_cannot_be_relabelled(key: str, value: Any) -> None:
    request = {
        "operation": "reveals",
        "regional": {"basin": {"diameter_m": 300, "site_type": "lake"}},
        "configuration": {
            "reveals": {"region_cutoff_m": "1000.0", "iterations": "1.0"}
        },
    }
    scientific: dict[str, Any] = {
        "algorithm": "REVEALS",
        "schema_version": "1.0.0",
        "parameters": {
            "basin_diameter_m": 300,
            "basin_type": "lake",
            "distance_weighting": "lsm unstable",
            "region_cutoff_m": 1000.0,
            "iterations": 1,
        },
    }
    validate_reveals_execution(scientific, request)
    scientific["parameters"][key] = value
    with pytest.raises(ValueError, match="REVEALS execution"):
        validate_reveals_execution(scientific, request)


def test_reader_contract_import_does_not_require_optional_engine() -> None:
    code = """
import sys
class RefuseEngine:
    def find_spec(self, fullname, path=None, target=None):
        if fullname == 'bijux_pollenomics_lra' or fullname.startswith('bijux_pollenomics_lra.'):
            raise ModuleNotFoundError(fullname)
sys.meta_path.insert(0, RefuseEngine())
from bijux_pollenomics.analysis.lra.outputs.reveals_execution_contract import validate_reveals_execution
assert callable(validate_reveals_execution)
"""
    subprocess.run([sys.executable, "-c", code], check=True)
