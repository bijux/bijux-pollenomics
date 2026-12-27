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
from tests.unit.analysis.lra.outputs.test_point_request_contract import _reseal

from ..support import request_fixture


@pytest.mark.parametrize(
    ("cutoff", "iterations"),
    [("1000.0", "1.0"), (" 1e3 ", "1e0"), (["1000"], ["1"])],
)
def test_numeric_configuration_survives_actual_reveals_readback(
    tmp_path: Path, cutoff: object, iterations: object
) -> None:
    request = request_fixture(tmp_path, "reveals")
    request["configuration"]["reveals"].update(
        region_cutoff_m=cutoff, iterations=iterations
    )
    binding = EngineBinding("bijux-pollenomics-lra", "0", "python-numpy-scipy", api)
    with patch.object(service, "load_engine", return_value=binding):
        product = service.run_lra_request(
            request, input_root=tmp_path, destination=tmp_path / "product"
        )
    read_lra_product(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    )


@pytest.mark.parametrize(
    ("field", "changed"), [("region_cutoff_m", "1001"), ("iterations", "2")]
)
def test_resealed_numeric_request_disagreement_is_refused(
    tmp_path: Path, field: str, changed: str
) -> None:
    request = request_fixture(tmp_path, "reveals")
    request["configuration"]["reveals"].update(
        region_cutoff_m="1000.0", iterations="1.0"
    )
    binding = EngineBinding("bijux-pollenomics-lra", "0", "python-numpy-scipy", api)
    with patch.object(service, "load_engine", return_value=binding):
        product = service.run_lra_request(
            request, input_root=tmp_path, destination=tmp_path / "product"
        )
    request["configuration"]["reveals"][field] = changed
    digest = _reseal(product.directory, request)
    with pytest.raises(ValueError, match="REVEALS execution"):
        read_lra_product(product.directory, expected_manifest_sha256=digest)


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
