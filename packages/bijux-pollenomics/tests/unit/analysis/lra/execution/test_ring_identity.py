"""A host product keeps the opt-in ring identities when reopened."""

import csv
import json
from pathlib import Path

import pytest

from bijux_pollenomics.analysis.lra.execution import service
from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product

from ..support import request_fixture


def test_paired_product_reopens_with_ring_identity(tmp_path: Path) -> None:
    payload = request_fixture(tmp_path, "lra")
    payload["configuration"]["love"].update(
        ring_identity_profile="ordered-ring-id-v1", retain_samples=True
    )
    product = service.run_lra_request(
        payload, input_root=tmp_path, destination=tmp_path / "product"
    )
    read_lra_product(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    )
    local = product.directory / "numerical/local_love"
    contract = json.loads((local / "result_contract.json").read_text())
    assert contract["schema_version"] == "1.1.0"
    with (local / "cover_mean.csv").open(newline="") as stream:
        assert list(csv.DictReader(stream))[0]["ring_id"] == "ring_1"
    with (local / "aux_ring_geometry.csv").open(newline="") as stream:
        assert list(csv.DictReader(stream))[0]["ring_id"] == "ring_1"
    from bijux_pollenomics.analysis.lra.outputs.contracts import _local

    geometry = local / "aux_ring_geometry.csv"
    text = geometry.read_text()
    geometry.write_text(text.replace("ring_1,", "ring_wrong,", 1))
    import pytest

    with pytest.raises(ValueError, match="ring geometry"):
        _local(local, payload, cover_policy="clip-and-renormalize")
    geometry.write_text(text)
    for name, message in (
        ("aux_cover_draw_accounting.csv", "accounting"),
        ("aux_cover_draw_covariance.csv", "covariance"),
    ):
        artifact = local / name
        original = artifact.read_text()
        artifact.write_text(original.replace("ring_1", "ring_wrong", 1))
        with pytest.raises(ValueError, match=message):
            _local(local, payload, cover_policy="clip-and-renormalize")
        artifact.write_text(original)


def test_capability_probe_is_specific_to_ring_identity() -> None:
    from dataclasses import dataclass
    from types import ModuleType, SimpleNamespace
    from typing import cast

    import pytest

    from bijux_pollenomics.analysis.lra.engine.discovery import (
        RING_IDENTITY_CAPABILITY,
        _require_optional_capability,
    )
    from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal

    @dataclass
    class Love:
        method: str
        basin: str
        diameter: int
        local: float
        maximum: int
        ring_identity_profile: str = "legacy-radius-v1"

        def as_dict(self) -> dict[str, str]:
            return {"ring_identity_profile": self.ring_identity_profile}

    @dataclass
    class Draw:
        local: float
        maximum: int
        ring_identity_profile: str = "legacy-radius-v1"

        def as_dict(self) -> dict[str, str]:
            return {"ring_identity_profile": self.ring_identity_profile}

    api = SimpleNamespace(
        LoveConfig=Love,
        RegionalDrawLoveConfig=Draw,
        run_love=lambda: None,
        run_love_from_regional_draws=lambda: None,
    )
    descriptor: dict[str, object] = {"capabilities": [RING_IDENTITY_CAPABILITY]}
    _require_optional_capability(
        cast(ModuleType, api), descriptor, RING_IDENTITY_CAPABILITY
    )

    @dataclass
    class Incomplete:
        local: float
        maximum: int

    api.RegionalDrawLoveConfig = Incomplete
    with pytest.raises(LRARefusal, match="without its facade"):
        _require_optional_capability(
            cast(ModuleType, api), descriptor, RING_IDENTITY_CAPABILITY
        )


def test_draw_fed_host_product_reopens_with_ring_identity(tmp_path: Path) -> None:
    from unittest.mock import patch

    from bijux_pollenomics.analysis.lra import publication_draws
    from bijux_pollenomics.analysis.lra.execution import regional_draw_love

    from ..support import regional_draw_love_fixture
    from ..test_publication_draws import _bundle, _pin
    from .test_regional_draw_love import _binding

    bundle, _ = _bundle(tmp_path)
    payload = regional_draw_love_fixture(
        tmp_path,
        bundle=bundle,
        checksums_sha256=_pin(bundle),
        local_site_id="small",
        cohort_disposition="included_method_control",
    )
    payload["configuration"]["love"]["ring_identity_profile"] = "ordered-ring-id-v1"
    binding = _binding()
    with (
        patch.object(regional_draw_love, "load_engine", return_value=binding),
        patch.object(publication_draws, "load_engine", return_value=binding),
    ):
        product = regional_draw_love.run_regional_draw_love_request(
            payload, input_root=tmp_path, destination=tmp_path / "draw-product"
        )
    read_lra_product(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    )
    contract = json.loads(
        (product.directory / "numerical/result_contract.json").read_text()
    )
    assert contract["ring_identity_profile"] == "ordered-ring-id-v1"


@pytest.mark.parametrize(
    ("method", "profile"),
    [
        ("optimized", "ring-taxon-preserving"),
        (" Optimized ", " Ring-Taxon-Preserving "),
    ],
)
def test_optimized_host_rejects_changed_or_missing_diagnostic_axis(
    tmp_path: Path, method: str, profile: str
) -> None:
    import math

    from bijux_pollenomics.analysis.lra.outputs.contracts import _local

    payload = request_fixture(tmp_path, "love")
    payload["method_profile"] = "ring-taxon-preserving"
    payload["configuration"]["love"].update(
        method=method,
        optimized_profile=profile,
        optimizer_backend="scipy.slsqp-simplex-uniform",
        optimizer_iterations=100,
        ring_identity_profile="ordered-ring-id-v1",
        optimized_output_policy="unrounded-v1",
        retain_samples=True,
        repeats=1,
        stochastic=False,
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
    product = service.run_lra_request(
        payload, input_root=tmp_path, destination=tmp_path / "optimized"
    )
    read_lra_product(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    )
    local = product.directory / "numerical"
    contract = json.loads((local / "result_contract.json").read_text())
    assert contract["optimized_output_policy"] == "unrounded-v1"
    assert set(contract["ring_indexed_samples"]) == {"cover", "pollen_percentages"}
    axis = local / "aux_optimizer_axis.csv"
    original = axis.read_text()
    axis.write_text(original.replace("ring_1", "ring_2"))
    with pytest.raises(ValueError, match="optimizer diagnostic axis"):
        _local(local, payload, cover_policy="source-raw")
    axis.unlink()
    with pytest.raises(ValueError, match="optimizer diagnostic axis"):
        _local(local, payload, cover_policy="source-raw")
