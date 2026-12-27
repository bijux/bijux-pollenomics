"""Host products preserve the numerical producer content receipt."""

import json
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from bijux_pollenomics.analysis.lra.engine.discovery import EngineBinding
from bijux_pollenomics.analysis.lra.execution import service
from bijux_pollenomics.analysis.lra.execution.adapter import (
    reconstruct as original_reconstruct,
)
from bijux_pollenomics.analysis.lra.inputs.validation import ValidatedRequest
from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product
from bijux_pollenomics_lra import api

from ..support import request_fixture


def test_host_product_retains_verified_reveals_contract(tmp_path: Path) -> None:
    request = request_fixture(tmp_path, "reveals")
    binding = EngineBinding("bijux-pollenomics-lra", "0", "python-numpy-scipy", api)
    destination = tmp_path / "product"
    with patch.object(service, "load_engine", return_value=binding):
        product = service.run_lra_request(
            request, input_root=tmp_path, destination=destination
        )
    verified = read_lra_product(
        destination,
        expected_manifest_sha256=product.manifest_sha256,
        require_verified_regional_parameters=True,
    )
    assert verified.regional_parameter_identity == "verified_typed_parameter_identity"
    contract = json.loads((destination / "numerical/result_contract.json").read_text())
    assert (
        contract["computation_content_identity"]["version"]
        == "lra-typed-content-sha256-v1"
    )


def test_host_does_not_publish_changed_reveals_result(tmp_path: Path) -> None:
    request = request_fixture(tmp_path, "reveals")
    binding = EngineBinding("bijux-pollenomics-lra", "0", "python-numpy-scipy", api)

    def mutate(binding: EngineBinding, request: ValidatedRequest) -> Any:
        result = original_reconstruct(binding, request)
        result.table.iloc[0, 2] = 123456789
        return result

    destination = tmp_path / "refused"
    with (
        patch.object(service, "load_engine", return_value=binding),
        patch.object(service, "reconstruct", side_effect=mutate),
        pytest.raises(ValueError, match="computation content"),
    ):
        service.run_lra_request(request, input_root=tmp_path, destination=destination)
    assert not destination.exists()
