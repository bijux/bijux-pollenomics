"""The host passes an explicitly selected series stream profile to the engine."""

from pathlib import Path
from types import ModuleType
from typing import Any
from unittest.mock import patch

import numpy as np
import pytest

from bijux_pollenomics.analysis.lra.engine.discovery import EngineBinding
from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.execution import service
from bijux_pollenomics.analysis.lra.execution.adapter import reconstruct
from bijux_pollenomics.analysis.lra.inputs.validation import validate_request
from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product
from bijux_pollenomics_lra import api as engine_api

from ..support import request_fixture

PROFILE = "coordinate-rational-sha256-v1"


def _request(root: Path) -> dict[str, Any]:
    payload = request_fixture(root, "series")
    payload["configuration"]["series_seed_profile"] = PROFILE
    payload["configuration"]["reveals"].update(stochastic=True, retain_samples=True)
    payload["configuration"]["love"].update(stochastic=True, retain_samples=True)
    for role in ("local", "regional"):
        first = payload[role]["samples"][0]
        payload[role]["samples"].append(
            {**first, "sample_id": role + "-2", "coordinate": 2}
        )
    return payload


def test_host_reconstructs_seeded_series_independent_of_row_order(
    tmp_path: Path,
) -> None:
    payload = _request(tmp_path)
    binding = EngineBinding(
        "bijux-pollenomics-lra", "0", "python-numpy-scipy", engine_api
    )
    first = reconstruct(binding, validate_request(payload, input_root=tmp_path))
    for role in ("local", "regional"):
        payload[role]["samples"].reverse()
    second = reconstruct(binding, validate_request(payload, input_root=tmp_path))
    for role in ("local", "regional"):
        sample = payload[role]["samples"][0]
        payload[role]["samples"].insert(
            0, {**sample, "sample_id": role + "-3", "coordinate": 3}
        )
    extended = reconstruct(binding, validate_request(payload, input_root=tmp_path))
    assert first.manifest.parameters["series_seed_profile"] == PROFILE
    for key in ("1", "2"):
        for candidate in (second, extended):
            assert (
                first.runs[key].regional.manifest.seed
                == candidate.runs[key].regional.manifest.seed
            )
            np.testing.assert_array_equal(
                first.runs[key].regional.samples, candidate.runs[key].regional.samples
            )


def test_host_publishes_selected_series_profile(tmp_path: Path) -> None:
    payload = _request(tmp_path)
    binding = EngineBinding(
        "bijux-pollenomics-lra", "0", "python-numpy-scipy", engine_api
    )
    destination = tmp_path / "series-product"
    with patch.object(service, "load_engine", return_value=binding):
        product = service.run_lra_request(
            payload, input_root=tmp_path, destination=destination
        )
    manifest = read_lra_product(
        destination, expected_manifest_sha256=product.manifest_sha256
    ).manifest()
    scientific = manifest["scientific_identity"]["engine_scientific_manifest"]
    assert scientific["parameters"]["series_seed_profile"] == PROFILE


def test_old_engine_refuses_selected_profile_and_nonseries_request(
    tmp_path: Path,
) -> None:
    payload = _request(tmp_path)
    old = ModuleType("old_engine")
    old.__dict__["extension_descriptor"] = lambda: {"capabilities": []}
    binding = EngineBinding("old", "0", "python-numpy-scipy", old)
    request = validate_request(payload, input_root=tmp_path)
    from bijux_pollenomics.analysis.lra.execution.adapter import (
        validate_engine_configuration,
    )

    with pytest.raises(LRARefusal) as error:
        validate_engine_configuration(binding, request)
    assert error.value.reason_code == "lra_extension_capability_unavailable"
    old.__dict__["extension_descriptor"] = lambda: {
        "capabilities": ["lra.series.coordinate-seed.rational-sha256-v1"]
    }
    old.__dict__["run_lra_series"] = lambda *_args: None
    with pytest.raises(LRARefusal) as error:
        validate_engine_configuration(binding, request)
    assert error.value.reason_code == "lra_extension_capability_invalid"
    payload["operation"] = "lra"
    with pytest.raises(LRARefusal) as error:
        validate_request(payload, input_root=tmp_path)
    assert error.value.reason_code == "unused_lra_configuration"
