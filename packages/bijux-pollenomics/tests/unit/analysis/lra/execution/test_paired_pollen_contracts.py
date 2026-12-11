"""Host products retain independently declared paired pollen draw semantics."""

import hashlib
import json
from pathlib import Path
from types import ModuleType
from typing import Any
from unittest.mock import patch

import pytest

from bijux_pollenomics.analysis.lra.engine.discovery import EngineBinding
from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.execution import service
from bijux_pollenomics.analysis.lra.outputs.contracts import validate_numerical_tables
from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product
from bijux_pollenomics_lra import api

from ..support import request_fixture


def test_host_writes_and_reopens_stage_specific_draw_contracts(tmp_path: Path) -> None:
    payload = request_fixture(tmp_path, "lra")
    payload["configuration"]["love"]["local_draw_profile"] = "shared-local-repeat-v1"
    payload["configuration"].update(
        regional_pollen_draws=[[[60, 40], [50, 50]]],
        regional_pollen_contract="fixed-total-counts-v1",
        local_pollen_draws=[[20, 80], [40, 60]],
        local_pollen_contract="percentage-composition-v1",
    )
    binding = EngineBinding("bijux-pollenomics-lra", "0", "python-numpy-scipy", api)
    destination = tmp_path / "paired-draw-product"
    with patch.object(service, "load_engine", return_value=binding):
        product = service.run_lra_request(
            payload, input_root=tmp_path, destination=destination
        )
    reopened = read_lra_product(
        destination, expected_manifest_sha256=product.manifest_sha256
    ).manifest()
    assert reopened["units"]["regional_pollen_draws"] == "count"
    assert reopened["units"]["local_pollen_draws"] == "percentage points"
    identity = reopened["scientific_identity"]["engine_scientific_manifest"]
    assert identity["parameters"]["regional_pollen_contract"] == "fixed-total-counts-v1"
    assert (
        identity["parameters"]["local_pollen_contract"] == "percentage-composition-v1"
    )
    assert "regional_pollen_draws" in identity["inputs"]
    assert "local_pollen_draws" in identity["inputs"]


def test_host_reopens_local_only_declaration(tmp_path: Path) -> None:
    payload = request_fixture(tmp_path, "lra")
    payload["configuration"]["love"]["local_draw_profile"] = "shared-local-repeat-v1"
    payload["configuration"].update(
        local_pollen_draws=[[20, 80], [40, 60]],
        local_pollen_contract="percentage-composition-v1",
    )
    binding = EngineBinding("bijux-pollenomics-lra", "0", "python-numpy-scipy", api)
    destination = tmp_path / "local-only"
    with patch.object(service, "load_engine", return_value=binding):
        product = service.run_lra_request(
            payload, input_root=tmp_path, destination=destination
        )
    identity = read_lra_product(
        destination, expected_manifest_sha256=product.manifest_sha256
    ).manifest()["scientific_identity"]["engine_scientific_manifest"]
    assert (
        identity["parameters"]["local_pollen_contract"] == "percentage-composition-v1"
    )
    assert "regional_pollen_contract" not in identity["parameters"]


def test_host_rejects_missing_declaration_and_old_engine(tmp_path: Path) -> None:
    payload = request_fixture(tmp_path, "lra")
    payload["configuration"]["regional_pollen_draws"] = [[[60, 40], [50, 50]]]
    binding = EngineBinding("bijux-pollenomics-lra", "0", "python-numpy-scipy", api)
    with (
        patch.object(service, "load_engine", return_value=binding),
        pytest.raises(LRARefusal) as error,
    ):
        service.validate_lra_inputs(payload, input_root=tmp_path)
    assert error.value.reason_code == "invalid_paired_pollen_declaration"
    payload["configuration"]["regional_pollen_contract"] = "fixed-total-counts-v1"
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


def test_host_refuses_declarations_on_nonpaired_routes(tmp_path: Path) -> None:
    payload = request_fixture(tmp_path, "reveals")
    payload["configuration"].update(
        regional_pollen_draws=[[[60, 40], [50, 50]]],
        regional_pollen_contract="fixed-total-counts-v1",
    )
    binding = EngineBinding("bijux-pollenomics-lra", "0", "python-numpy-scipy", api)
    with (
        patch.object(service, "load_engine", return_value=binding),
        pytest.raises(LRARefusal) as error,
    ):
        service.validate_lra_inputs(payload, input_root=tmp_path)
    assert error.value.reason_code == "unsupported_paired_pollen_operation"


def test_falsely_advertising_engine_cannot_publish_ignored_draws(
    tmp_path: Path,
) -> None:
    payload = request_fixture(tmp_path, "lra")
    payload["configuration"].update(
        regional_pollen_draws=[[[60, 40], [50, 50]]],
        regional_pollen_contract="fixed-total-counts-v1",
    )
    original = api.run_lra

    def ignore_draws(
        *args: Any,
        input_ownership: str = "borrowed",
        regional_pollen_draws: object = None,
        regional_pollen_contract: object = None,
        local_pollen_draws: object = None,
        local_pollen_contract: object = None,
    ) -> object:
        return original(*args, input_ownership=input_ownership)

    binding = EngineBinding("bijux-pollenomics-lra", "0", "python-numpy-scipy", api)
    with (
        patch.object(api, "run_lra", ignore_draws),
        patch.object(service, "load_engine", return_value=binding),
        pytest.raises(LRARefusal) as error,
    ):
        service.run_lra_request(
            payload, input_root=tmp_path, destination=tmp_path / "forged"
        )
    assert error.value.reason_code == "invalid_lra_product"
    assert not (tmp_path / "forged").exists()


def test_reopen_refuses_changed_saved_draw_identity(tmp_path: Path) -> None:
    payload = request_fixture(tmp_path, "lra")
    payload["configuration"].update(
        regional_pollen_draws=[[[60, 40], [50, 50]]],
        regional_pollen_contract="fixed-total-counts-v1",
    )
    binding = EngineBinding("bijux-pollenomics-lra", "0", "python-numpy-scipy", api)
    destination = tmp_path / "product"
    with patch.object(service, "load_engine", return_value=binding):
        product = service.run_lra_request(
            payload, input_root=tmp_path, destination=destination
        )
    parent_path = destination / "numerical/run_manifest.json"
    parent = json.loads(parent_path.read_text())
    child_path = destination / "numerical/regional_reveals/run_manifest.json"
    child = json.loads(child_path.read_text())
    child["inputs"]["pollen_draws"] = "0" * 64
    child_path.write_text(json.dumps(child))
    child_identity = {k: v for k, v in child.items() if k != "generated_at_utc"}
    encoded_child = json.dumps(
        child_identity,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode()
    parent["parameters"]["regional_child_manifest_sha256"] = hashlib.sha256(
        encoded_child
    ).hexdigest()
    parent["inputs"]["regional_pollen_draws"] = "0" * 64
    parent_path.write_text(json.dumps(parent))
    parent_identity = {k: v for k, v in parent.items() if k != "generated_at_utc"}
    (destination / "scientific_manifest.json").write_text(json.dumps(parent_identity))
    with pytest.raises(ValueError, match="draw identity"):
        validate_numerical_tables(destination, payload)
    with pytest.raises(ValueError):
        read_lra_product(destination, expected_manifest_sha256=product.manifest_sha256)
