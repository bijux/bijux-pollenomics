"""Host products retain the selected optimized output precision contract."""

import json
import math
from pathlib import Path
from types import ModuleType
from typing import Any
from unittest.mock import patch

import numpy as np
import pytest

from bijux_pollenomics.analysis.lra.engine.discovery import EngineBinding
from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.execution import service
from bijux_pollenomics.analysis.lra.execution.adapter import (
    validate_engine_configuration,
)
from bijux_pollenomics.analysis.lra.inputs.validation import validate_request
from bijux_pollenomics.analysis.lra.outputs.contracts import validate_numerical_tables
from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product
from bijux_pollenomics_lra import api

from ..support import request_fixture


def _request(tmp_path: Path, operation: str = "love") -> dict[str, Any]:
    payload = request_fixture(tmp_path, operation)
    payload["method_profile"] = "ring-taxon-preserving"
    payload["configuration"]["love"].update(
        method="optimized",
        optimized_profile="ring-taxon-preserving",
        optimizer_backend="scipy.slsqp-simplex-uniform",
        optimizer_iterations=300,
        optimizer_max_evaluations=16000,
        optimizer_tolerance=1e-8,
        repeats=1,
        retain_samples=True,
        optimized_output_policy="unrounded-v1",
    )
    area = math.pi * (400**2 - 200**2)
    payload["rings"].append(
        {
            **payload["rings"][0],
            "inner_m": 200,
            "outer_m": 400,
            "mean_m": 300,
            "ring_area_m2": area,
            "terrestrial_area_m2": area,
        }
    )
    return payload


def test_host_publishes_and_reopens_unrounded_optimized_output(tmp_path: Path) -> None:
    payload = _request(tmp_path)
    binding = EngineBinding("bijux-pollenomics-lra", "0", "python-numpy-scipy", api)
    destination = tmp_path / "optimized"
    with patch.object(service, "load_engine", return_value=binding):
        product = service.run_lra_request(
            payload, input_root=tmp_path, destination=destination
        )
    verified = read_lra_product(
        destination, expected_manifest_sha256=product.manifest_sha256
    )
    assert (
        verified.manifest()["scientific_identity"]["engine_scientific_manifest"][
            "parameters"
        ]["optimized_output_policy"]
        == "unrounded-v1"
    )
    contract = json.loads((destination / "numerical/result_contract.json").read_text())
    assert contract["optimized_output_policy"] == "unrounded-v1"
    with np.load(destination / "numerical/monte_carlo_samples.npz") as samples:
        cover = samples["cover"][0, 0]
        assert cover.sum() == pytest.approx(1, abs=1e-12)
        assert not np.array_equal(
            samples["pollen_percentages"], np.round(samples["pollen_percentages"], 2)
        )


def test_host_refuses_unrounded_policy_with_older_engine(tmp_path: Path) -> None:
    payload = _request(tmp_path)
    old = ModuleType("old_engine")
    old.__dict__["extension_descriptor"] = lambda: {"capabilities": []}
    with pytest.raises(LRARefusal) as error:
        validate_engine_configuration(
            EngineBinding("old", "0", "python-numpy-scipy", old),
            validate_request(payload, input_root=tmp_path),
        )
    assert error.value.reason_code == "lra_extension_capability_unavailable"


def test_paired_host_reopens_nested_unrounded_contract_and_refuses_mismatch(
    tmp_path: Path,
) -> None:
    payload = _request(tmp_path, "lra")
    binding = EngineBinding("bijux-pollenomics-lra", "0", "python-numpy-scipy", api)
    destination = tmp_path / "paired"
    with patch.object(service, "load_engine", return_value=binding):
        product = service.run_lra_request(
            payload, input_root=tmp_path, destination=destination
        )
    read_lra_product(destination, expected_manifest_sha256=product.manifest_sha256)
    path = destination / "numerical/local_love/result_contract.json"
    contract = json.loads(path.read_text())
    assert contract["optimized_output_policy"] == "unrounded-v1"
    contract["optimized_output_policy"] = "source-compatible-v1"
    path.write_text(json.dumps(contract))
    with pytest.raises(ValueError, match="output policy differs"):
        validate_numerical_tables(destination, payload)


def test_host_does_not_forward_explicit_source_default_to_old_config(
    tmp_path: Path,
) -> None:
    payload = _request(tmp_path)
    payload["configuration"]["love"]["optimized_output_policy"] = "source-compatible-v1"
    old = ModuleType("old_engine")
    old.__dict__.update(api.__dict__)

    def legacy_love_config(**kwargs: Any) -> Any:
        assert "optimized_output_policy" not in kwargs
        return api.LoveConfig(**kwargs)

    old.__dict__["LoveConfig"] = legacy_love_config
    validate_engine_configuration(
        EngineBinding("old", "0", "python-numpy-scipy", old),
        validate_request(payload, input_root=tmp_path),
    )
