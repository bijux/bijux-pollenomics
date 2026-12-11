"""Exercise unrounded paired draws through host admission and publication."""

import json
from pathlib import Path
from typing import Any
from unittest.mock import patch

import numpy as np
import pytest

from bijux_pollenomics.analysis.lra.engine.discovery import UNROUNDED_REVEALS_CAPABILITY
from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.execution import service
from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product

from ..support import request_fixture


def _request(root: Path) -> dict[str, Any]:
    payload = request_fixture(root, "lra")
    payload["method_profile"] = "unrounded-reveals-analytical-v1"
    payload["configuration"]["reveals"].update(
        draw_precision="unrounded-v1", retain_samples=True
    )
    payload["regional"]["samples"][0]["counts"] = [1, 1]
    payload["parameters"][0]["ppe"] = 1e7
    payload["parameters"][1]["ppe"] = 1
    return payload


def test_host_requires_unrounded_capability(tmp_path: Path) -> None:
    payload = _request(tmp_path)
    with (
        patch.object(service, "load_engine") as loader,
        patch.object(service, "validate_engine_configuration"),
    ):
        service.validate_lra_inputs(payload, input_root=tmp_path)
    loader.assert_called_once_with(required_capability=UNROUNDED_REVEALS_CAPABILITY)


def test_profile_cannot_be_labelled_as_source_replay(tmp_path: Path) -> None:
    payload = _request(tmp_path)
    payload["method_profile"] = "disqover-0.9.14-source-compatible"
    with pytest.raises(LRARefusal, match="Unrounded REVEALS"):
        service.validate_lra_inputs(payload, input_root=tmp_path)


def test_unrounded_profile_requires_coupled_analytical_lra(tmp_path: Path) -> None:
    payload = _request(tmp_path)
    payload["configuration"]["couple_regional_draws"] = False
    with pytest.raises(LRARefusal, match="paired analytical profile"):
        service.validate_lra_inputs(payload, input_root=tmp_path)


def test_unrounded_series_and_coordinate_seed_require_both_capabilities(
    tmp_path: Path,
) -> None:
    payload = _request(tmp_path)
    payload["operation"] = "series"
    payload["configuration"]["series_seed_profile"] = "coordinate-rational-sha256-v1"
    request = service.validate_lra_inputs(payload, input_root=tmp_path)
    assert (
        request.payload()["configuration"]["series_seed_profile"]
        == "coordinate-rational-sha256-v1"
    )


def test_unrounded_paired_product_reopens_with_positive_draw(tmp_path: Path) -> None:
    payload = _request(tmp_path)
    payload["configuration"]["love"]["local_draw_profile"] = "shared-local-repeat-v1"
    product = service.run_lra_request(
        payload, input_root=tmp_path, destination=tmp_path / "product"
    )
    read_lra_product(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    )
    parent = json.loads((product.directory / "numerical/run_manifest.json").read_text())
    assert parent["parameters"]["reveals"]["draw_precision"] == "unrounded-v1"
    assert (
        parent["parameters"]["love"]["local_draw_profile"] == "shared-local-repeat-v1"
    )
    with np.load(
        product.directory / "numerical/regional_reveals/monte_carlo_samples.npz"
    ) as archive:
        assert archive["cover"][0, 0, 0] > 0
