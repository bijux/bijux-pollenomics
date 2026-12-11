"""The host runs caller-supplied joint PPE through the paired workflow."""

from pathlib import Path
from types import ModuleType
from unittest.mock import patch

import numpy as np
import pytest

from bijux_pollenomics.analysis.lra.engine.discovery import EngineBinding
from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.execution import service
from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product
from bijux_pollenomics_lra import api

from ..support import request_fixture


@pytest.mark.parametrize("unrounded", [False, True])
def test_host_publishes_joint_ppe_paired_product(
    tmp_path: Path, unrounded: bool
) -> None:
    payload = request_fixture(tmp_path, "lra")
    if unrounded:
        payload["method_profile"] = "unrounded-reveals-analytical-v1"
        payload["configuration"]["reveals"]["draw_precision"] = "unrounded-v1"
    payload["configuration"]["love"].update(
        local_draw_profile="shared-local-repeat-v1", retain_samples=True
    )
    payload["configuration"]["joint_ppe_draws"] = [[2.0, 4.0], [4.0, 3.0]]
    binding = EngineBinding("bijux-pollenomics-lra", "0", "python-numpy-scipy", api)
    destination = tmp_path / "joint-product"
    with patch.object(service, "load_engine", return_value=binding):
        product = service.run_lra_request(
            payload, input_root=tmp_path, destination=destination
        )
    scientific = read_lra_product(
        destination, expected_manifest_sha256=product.manifest_sha256
    ).manifest()["scientific_identity"]["engine_scientific_manifest"]
    assert scientific["parameters"]["joint_ppe_profile"] == "caller-shared-repeat-v1"
    if unrounded:
        assert scientific["parameters"]["reveals"]["draw_precision"] == "unrounded-v1"
    assert "joint_ppe_draws" in scientific["inputs"]
    with np.load(
        destination / "numerical/local_love/monte_carlo_samples.npz"
    ) as samples:
        np.testing.assert_array_equal(samples["local_ppe"], [[2, 4], [4, 3]])


def test_host_refuses_joint_ppe_with_older_engine(tmp_path: Path) -> None:
    payload = request_fixture(tmp_path, "lra")
    payload["configuration"]["joint_ppe_draws"] = [[2, 4], [4, 3]]
    old = ModuleType("old")
    old.__dict__["extension_descriptor"] = lambda: {"capabilities": []}
    with (
        patch.object(
            service,
            "load_engine",
            return_value=EngineBinding("old", "0", "python-numpy-scipy", old),
        ),
        pytest.raises(LRARefusal) as error,
    ):
        service.validate_lra_inputs(payload, input_root=tmp_path)
    assert error.value.reason_code == "lra_extension_capability_unavailable"
