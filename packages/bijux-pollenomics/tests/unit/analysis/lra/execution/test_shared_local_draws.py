"""Host requests can explicitly select coherent local uncertainty across rings."""

import math
from pathlib import Path
from types import ModuleType
from typing import Any
from unittest.mock import patch

import numpy as np
import pytest

from bijux_pollenomics.analysis.lra import publication_draws
from bijux_pollenomics.analysis.lra.engine.discovery import EngineBinding
from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.execution import regional_draw_love, service
from bijux_pollenomics.analysis.lra.inputs.validation import validate_request
from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product
from bijux_pollenomics_lra import api as engine_api

from ..support import regional_draw_love_fixture, request_fixture
from ..test_publication_draws import _bundle, _pin

PROFILE = "shared-local-repeat-v1"


def _add_ring(payload: dict[str, Any]) -> None:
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
    payload["configuration"]["love"].update(
        max_ring=2,
        stochastic=True,
        retain_samples=True,
        ppe_error=True,
        local_draw_profile=PROFILE,
    )


def _binding() -> EngineBinding:
    return EngineBinding("bijux-pollenomics-lra", "0", "python-numpy-scipy", engine_api)


def _assert_product(destination: Path, manifest_sha256: str, repeats: int) -> None:
    manifest = read_lra_product(
        destination, expected_manifest_sha256=manifest_sha256
    ).manifest()
    scientific = manifest["scientific_identity"]["engine_scientific_manifest"]
    assert scientific["parameters"]["local_draw_profile"] == PROFILE
    assert "effective_local_ppe" in scientific["inputs"]
    assert "effective_local_counts" in scientific["inputs"]
    with np.load(destination / "numerical/monte_carlo_samples.npz") as samples:
        assert samples["local_ppe"].shape[0] == repeats
        assert samples["local_counts"].shape == samples["local_ppe"].shape
        assert samples["raw_cover"].shape[:2] == (repeats, 2)


def test_standard_love_host_publishes_shared_realizations(tmp_path: Path) -> None:
    payload = request_fixture(tmp_path, "love")
    _add_ring(payload)
    destination = tmp_path / "standard-product"
    with patch.object(service, "load_engine", return_value=_binding()):
        product = service.run_lra_request(
            payload, input_root=tmp_path, destination=destination
        )
    _assert_product(destination, product.manifest_sha256, 2)


def test_draw_fed_love_host_publishes_shared_realizations(tmp_path: Path) -> None:
    bundle, _ = _bundle(tmp_path)
    payload = regional_draw_love_fixture(
        tmp_path, bundle=bundle, checksums_sha256=_pin(bundle)
    )
    _add_ring(payload)
    destination = tmp_path / "draw-fed-product"
    with (
        patch.object(regional_draw_love, "load_engine", return_value=_binding()),
        patch.object(publication_draws, "load_engine", return_value=_binding()),
    ):
        product = regional_draw_love.run_regional_draw_love_request(
            payload, input_root=tmp_path, destination=destination
        )
    _assert_product(destination, product.manifest_sha256, 1000)


def test_host_refuses_unsupported_selected_engine(tmp_path: Path) -> None:
    from bijux_pollenomics.analysis.lra.execution.adapter import (
        validate_engine_configuration,
    )

    payload = request_fixture(tmp_path, "love")
    _add_ring(payload)
    old = ModuleType("old_engine")
    old.__dict__["extension_descriptor"] = lambda: {"capabilities": []}
    with pytest.raises(LRARefusal) as error:
        validate_engine_configuration(
            EngineBinding("old", "0", "python-numpy-scipy", old),
            validate_request(payload, input_root=tmp_path),
        )
    assert error.value.reason_code == "lra_extension_capability_unavailable"
