"""Declared scalar radial support reaches paired host products."""

import json
import math
from pathlib import Path
from types import ModuleType
from typing import Any
from unittest.mock import patch

import pytest

from bijux_pollenomics.analysis.lra.engine.discovery import EngineBinding
from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.execution import service
from bijux_pollenomics.analysis.lra.execution.adapter import (
    validate_engine_configuration,
)
from bijux_pollenomics.analysis.lra.inputs.validation import validate_request
from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product
from bijux_pollenomics_lra import api

from ..support import request_fixture


def _request(root: Path, operation: str = "lra") -> dict[str, Any]:
    payload = request_fixture(root, operation)
    payload["method_profile"] = "ring-taxon-preserving"
    payload["configuration"]["reveals"].update(region_cutoff_m=1000, iterations=1)
    payload["configuration"]["love"].update(
        method="optimized",
        optimized_profile="ring-taxon-preserving",
        optimizer_backend="scipy.slsqp-simplex-uniform",
        optimizer_iterations=300,
        optimizer_max_evaluations=16000,
        optimizer_tolerance=1e-8,
        repeats=1,
    )
    payload["rings"] = [
        {
            "inner_m": lo,
            "outer_m": hi,
            "mean_m": (lo + hi) / 2,
            "ring_area_m2": math.pi * (hi * hi - lo * lo),
            "terrestrial_area_m2": math.pi * (hi * hi - lo * lo),
            "geometry_evidence_id": "geometry",
        }
        for lo, hi in ((10, 200), (200, 600), (600, 1000))
    ]
    if operation == "series":
        payload["configuration"]["series_seed_profile"] = (
            "coordinate-rational-sha256-v1"
        )
        for role in ("local", "regional"):
            original = payload[role]["samples"][0]
            payload[role]["samples"].append(
                {**original, "sample_id": role + "-2", "coordinate": 2}
            )
    payload["configuration"]["radial_support_contract"] = {
        "mode": "matched-radii-v1",
        "local_origin_id": "local",
        "regional_origin_id": "regional",
        "decision_id": "decision",
    }
    return payload


@pytest.mark.parametrize("operation", ["lra", "series"])
def test_host_publishes_declared_support(tmp_path: Path, operation: str) -> None:
    payload = _request(tmp_path, operation)
    binding = EngineBinding("bijux-pollenomics-lra", "0", "python-numpy-scipy", api)
    with patch.object(service, "load_engine", return_value=binding):
        product = service.run_lra_request(
            payload, input_root=tmp_path, destination=tmp_path / "product"
        )
    read_lra_product(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    )
    numerical = product.directory / "numerical"
    if operation == "series":
        index = json.loads((numerical / "series_index.json").read_text())
        assert len(index) == 2
        paths = [numerical / row["path"] for row in index]
    else:
        paths = [numerical]
    for path in paths:
        manifest = json.loads((path / "run_manifest.json").read_text())
        settings = manifest["parameters"]
        assert settings["input_ownership"] == "snapshot"
        support = settings["effective_regional_extent"]["declared_radial_support"]
        assert support["contract"]["decision_id"] == "decision"
        assert support["uncovered_intervals_m"] == []
        assert support["beyond_cutoff_intervals_m"] == []


def test_host_publishes_ordered_optimized_profile(tmp_path: Path) -> None:
    payload = _request(tmp_path)
    payload["method_profile"] = "ordered-radial-optimized-v1"
    payload["configuration"]["love"]["optimized_profile"] = (
        "ordered-radial-partition-v1"
    )
    binding = EngineBinding("bijux-pollenomics-lra", "0", "python-numpy-scipy", api)
    with patch.object(service, "load_engine", return_value=binding):
        product = service.run_lra_request(
            payload, input_root=tmp_path, destination=tmp_path / "product"
        )
    read_lra_product(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    )
    manifest = json.loads(
        (product.directory / "numerical/run_manifest.json").read_text()
    )
    assert (
        manifest["parameters"]["effective_regional_extent"]["declared_radial_support"][
            "uncovered_intervals_m"
        ]
        == []
    )


def test_host_publishes_ordered_analytical_profile(tmp_path: Path) -> None:
    payload = _request(tmp_path)
    payload["method_profile"] = "ordered-radial-analytical-v1"
    payload["configuration"].pop("radial_support_contract")
    payload["configuration"]["reveals"]["region_cutoff_m"] = 100_000
    love = payload["configuration"]["love"]
    for key in (
        "optimized_profile",
        "optimizer_backend",
        "optimizer_iterations",
        "optimizer_max_evaluations",
        "optimizer_tolerance",
    ):
        love.pop(key, None)
    love.update(
        method="analytical", analytical_deposition_profile="ordered-radial-partition-v1"
    )
    binding = EngineBinding("bijux-pollenomics-lra", "0", "python-numpy-scipy", api)
    with patch.object(service, "load_engine", return_value=binding):
        product = service.run_lra_request(
            payload, input_root=tmp_path, destination=tmp_path / "product"
        )
    read_lra_product(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    )
    manifest = json.loads(
        (product.directory / "numerical/run_manifest.json").read_text()
    )
    assert (
        manifest["parameters"]["effective_regional_extent"]["love_deposition_support"][
            "kind"
        ]
        == "ordered-radial-partition"
    )


@pytest.mark.parametrize("method", ["analytical", "optimized"])
def test_host_refuses_ordered_profile_with_source_compatible_label(
    tmp_path: Path, method: str
) -> None:
    payload = _request(tmp_path)
    payload["method_profile"] = "disqover-0.9.14-source-compatible"
    love = payload["configuration"]["love"]
    if method == "analytical":
        love.update(
            method="analytical",
            analytical_deposition_profile="ordered-radial-partition-v1",
        )
        love.pop("optimized_profile", None)
    else:
        love["optimized_profile"] = "ordered-radial-partition-v1"
    with pytest.raises(LRARefusal) as error:
        validate_request(payload, input_root=tmp_path)
    assert error.value.reason_code == "method_profile_configuration_mismatch"


def test_host_requires_capability(tmp_path: Path) -> None:
    payload = _request(tmp_path)
    old = ModuleType("old_engine")
    old.__dict__["extension_descriptor"] = lambda: {"capabilities": []}
    with pytest.raises(LRARefusal) as error:
        validate_engine_configuration(
            EngineBinding("old", "0", "python-numpy-scipy", old),
            validate_request(payload, input_root=tmp_path),
        )
    assert error.value.reason_code == "lra_extension_capability_unavailable"


def _change_ring(payload: dict[str, Any], index: int, low: float, high: float) -> None:
    ring = payload["rings"][index]
    ring.update(
        inner_m=low,
        outer_m=high,
        mean_m=(low + high) / 2,
        ring_area_m2=math.pi * (high * high - low * low),
        terrestrial_area_m2=math.pi * (high * high - low * low),
    )


def test_gap_refused_before_publication(tmp_path: Path) -> None:
    payload = _request(tmp_path)
    _change_ring(payload, 1, 250, 600)
    binding = EngineBinding("bijux-pollenomics-lra", "0", "python-numpy-scipy", api)
    with (
        patch.object(service, "load_engine", return_value=binding),
        pytest.raises(LRARefusal) as error,
    ):
        service.run_lra_request(
            payload, input_root=tmp_path, destination=tmp_path / "product"
        )
    assert error.value.reason_code == "incompatible_radial_support"
    assert not (tmp_path / "product").exists()


def test_named_contrast_records_gap_and_overrun(tmp_path: Path) -> None:
    payload = _request(tmp_path)
    _change_ring(payload, 1, 250, 600)
    _change_ring(payload, 2, 600, 1100)
    payload["configuration"]["radial_support_contract"].update(
        mode="named-radii-comparison-v1",
        comparison_id="comparison",
        interpretation="contrasting modeled extents",
    )
    binding = EngineBinding("bijux-pollenomics-lra", "0", "python-numpy-scipy", api)
    with patch.object(service, "load_engine", return_value=binding):
        product = service.run_lra_request(
            payload, input_root=tmp_path, destination=tmp_path / "product"
        )
    read_lra_product(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    )
    run = json.loads((product.directory / "numerical/run_manifest.json").read_text())
    support = run["parameters"]["effective_regional_extent"]["declared_radial_support"]
    assert support["uncovered_intervals_m"] == [[200, 250]]
    assert support["beyond_cutoff_intervals_m"] == [[1000, 1100]]


def test_saved_support_must_match_request(tmp_path: Path) -> None:
    from bijux_pollenomics.analysis.lra.outputs.contracts import (
        validate_numerical_tables,
    )

    payload = _request(tmp_path)
    binding = EngineBinding("bijux-pollenomics-lra", "0", "python-numpy-scipy", api)
    with patch.object(service, "load_engine", return_value=binding):
        product = service.run_lra_request(
            payload, input_root=tmp_path, destination=tmp_path / "product"
        )
    manifest = product.directory / "numerical/run_manifest.json"
    contents = json.loads(manifest.read_text())
    contents["parameters"]["effective_regional_extent"]["declared_radial_support"][
        "rings"
    ][1]["inner_m"] = 201
    manifest.write_text(json.dumps(contents))
    with pytest.raises(ValueError, match="radial support"):
        validate_numerical_tables(product.directory, payload)


def test_false_capability_advertisement_is_refused(tmp_path: Path) -> None:
    payload = _request(tmp_path)
    old = ModuleType("old_engine")
    old.__dict__["extension_descriptor"] = lambda: {
        "capabilities": ["lra.paired.declared-radial-support-v1"]
    }
    with pytest.raises(LRARefusal) as error:
        validate_engine_configuration(
            EngineBinding("old", "0", "python-numpy-scipy", old),
            validate_request(payload, input_root=tmp_path),
        )
    assert error.value.reason_code == "lra_extension_capability_invalid"


@pytest.mark.parametrize("operation", ["lra", "series"])
@pytest.mark.parametrize(
    ("cutoff", "iterations"), [("1000.0", "1.0"), (" 1e3 ", "1e0"), (["1000"], ["1"])]
)
def test_numeric_text_configuration_retains_host_compatibility(
    tmp_path: Path, operation: str, cutoff: object, iterations: object
) -> None:
    payload = _request(tmp_path, operation)
    payload["configuration"]["reveals"].update(
        region_cutoff_m=cutoff, iterations=iterations
    )
    binding = EngineBinding("bijux-pollenomics-lra", "0", "python-numpy-scipy", api)
    with patch.object(service, "load_engine", return_value=binding):
        product = service.run_lra_request(
            payload, input_root=tmp_path, destination=tmp_path / "product"
        )
    read_lra_product(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    )


@pytest.mark.parametrize(
    "change", ["boolean-index", "numeric-flag", "false-scope", "extra-field"]
)
def test_both_saved_support_copies_must_preserve_types_and_scope(
    tmp_path: Path, change: str
) -> None:
    from bijux_pollenomics.analysis.lra.outputs.contracts import (
        validate_numerical_tables,
    )

    payload = _request(tmp_path)
    binding = EngineBinding("bijux-pollenomics-lra", "0", "python-numpy-scipy", api)
    with patch.object(service, "load_engine", return_value=binding):
        product = service.run_lra_request(
            payload, input_root=tmp_path, destination=tmp_path / "product"
        )
    for path in (
        product.directory / "numerical/run_manifest.json",
        product.directory / "numerical/local_love/run_manifest.json",
    ):
        contents = json.loads(path.read_text())
        support = contents["parameters"]["effective_regional_extent"][
            "declared_radial_support"
        ]
        if change == "boolean-index":
            support["rings"][0]["ring_index"] = True
        elif change == "numeric-flag":
            support["rings"][0]["within_max_ring"] = 1
        elif change == "false-scope":
            support["scope"] = "geographic and physical support are established"
        else:
            support["scientifically_validated"] = True
        path.write_text(json.dumps(contents))
    with pytest.raises(ValueError, match="radial support"):
        validate_numerical_tables(product.directory, payload)


@pytest.mark.parametrize("change", ["contract", "ownership", "empty-series"])
def test_series_parent_support_is_bound_to_request(tmp_path: Path, change: str) -> None:
    from bijux_pollenomics.analysis.lra.outputs.contracts import (
        validate_numerical_tables,
    )

    payload = _request(tmp_path, "series")
    binding = EngineBinding("bijux-pollenomics-lra", "0", "python-numpy-scipy", api)
    with patch.object(service, "load_engine", return_value=binding):
        product = service.run_lra_request(
            payload, input_root=tmp_path, destination=tmp_path / "product"
        )
    manifest = product.directory / "numerical/run_manifest.json"
    contents = json.loads(manifest.read_text())
    if change == "contract":
        contents["parameters"]["radial_support_contract"] = {"mode": "invented"}
    elif change == "ownership":
        contents["parameters"]["input_ownership"] = "borrowed"
    else:
        (product.directory / "numerical/series_index.json").write_text("[]")
        payload["local"]["samples"] = []
    manifest.write_text(json.dumps(contents))
    with pytest.raises(ValueError, match="radial support|Series index"):
        validate_numerical_tables(product.directory, payload)
