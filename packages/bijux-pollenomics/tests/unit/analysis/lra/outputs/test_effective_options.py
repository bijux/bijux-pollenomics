"""Exercise effective LOVE options through real publication and readback."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

import pytest

from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.execution.service import run_lra_request
from bijux_pollenomics.analysis.lra.outputs.reading import _inventory, read_lra_product

from ..support import request_fixture


def _reseal(root: Path) -> None:
    """Re-identify edited bytes so reader tests exercise semantics, not stale pins."""
    manifest_path = root / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    inventory = _inventory(root)
    identity = manifest["scientific_identity"]
    identity["numerical_files"] = {
        key.removeprefix("numerical/"): value
        for key, value in inventory.items()
        if key.startswith("numerical/")
        and Path(key).name
        not in {"run_manifest.json", "checksums.json", "sha256_manifest.json"}
    }
    encoded = (
        json.dumps(identity, sort_keys=True, separators=(",", ":"), allow_nan=False)
        + "\n"
    ).encode()
    manifest["scientific_content_sha256"] = hashlib.sha256(encoded).hexdigest()
    manifest["files"] = inventory
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")


def test_missing_cover_policy_cannot_admit_adjusted_signed_output(
    tmp_path: Path,
) -> None:
    payload = request_fixture(tmp_path, "love")
    payload["local"]["samples"][0]["counts"] = [0, 100]
    product = run_lra_request(
        payload, input_root=tmp_path, destination=tmp_path / "product"
    )
    root = product.directory
    read_lra_product(root, expected_manifest_sha256=product.manifest_sha256)
    contract_path = root / "numerical/result_contract.json"
    contract = json.loads(contract_path.read_bytes())
    del contract["analytical_cover_policy"]
    contract_path.write_text(json.dumps(contract) + "\n")
    cover_path = root / "numerical/cover_mean.csv"
    with cover_path.open(newline="") as stream:
        rows = list(csv.reader(stream))
    rows[1][1:] = ["-0.25", "1.25"]
    with cover_path.open("w", newline="") as stream:
        csv.writer(stream).writerows(rows)
    _reseal(root)
    with pytest.raises(LRARefusal, match="policy"):
        read_lra_product(root)


def test_integral_float_ring_limit_has_consistent_execution_and_readback(
    tmp_path: Path,
) -> None:
    payload = request_fixture(tmp_path, "love")
    payload["configuration"]["love"]["max_ring"] = 1.0
    product = run_lra_request(
        payload, input_root=tmp_path, destination=tmp_path / "product"
    )
    read_lra_product(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    )


def test_changed_regional_kernel_does_not_pass_saved_product_reader(
    tmp_path: Path,
) -> None:
    payload = request_fixture(tmp_path, "lra")
    product = run_lra_request(
        payload, input_root=tmp_path, destination=tmp_path / "product"
    )
    path = product.directory / "numerical/regional_reveals/reconstruction.csv"
    with path.open(newline="") as stream:
        rows = list(csv.reader(stream))
    rows[1][0] = "unrelated-kernel"
    with path.open("w", newline="") as stream:
        csv.writer(stream).writerows(rows)
    _reseal(product.directory)
    with pytest.raises(LRARefusal, match="weight|kernel"):
        read_lra_product(product.directory)


def test_padded_method_is_normalized_before_output_contract(tmp_path: Path) -> None:
    payload = request_fixture(tmp_path, "love")
    payload["configuration"]["love"]["method"] = " Analytical "
    product = run_lra_request(
        payload, input_root=tmp_path, destination=tmp_path / "product"
    )
    read_lra_product(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    )


@pytest.mark.parametrize("profile", ["source-compatible-v1", "unrounded-v1"])
def test_optimized_profiles_keep_executed_options_in_saved_witness(
    tmp_path: Path, profile: str
) -> None:
    from unittest.mock import patch

    from bijux_pollenomics.analysis.lra.engine.discovery import EngineBinding
    from bijux_pollenomics.analysis.lra.execution import service
    from bijux_pollenomics_lra import api

    from ..execution.test_optimized_output_precision import _request

    payload = _request(tmp_path)
    payload["configuration"]["love"]["optimized_output_policy"] = profile
    binding = EngineBinding("bijux-pollenomics-lra", "0", "python-numpy-scipy", api)
    with patch.object(service, "load_engine", return_value=binding):
        product = run_lra_request(
            payload, input_root=tmp_path, destination=tmp_path / "product"
        )
    verified = read_lra_product(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    )
    contract_path = product.directory / "numerical/result_contract.json"
    contract = json.loads(contract_path.read_bytes())
    assert contract["effective_options"] == {
        "schema_version": "love-effective-options.v1",
        "method": "optimized",
        "max_ring": 1,
        "distance_weighting": "lsm unstable",
        "analytical_cover_policy": None,
        "optimized_output_policy": profile,
    }
    assert (
        verified.manifest()["scientific_identity"]["engine_scientific_manifest"][
            "parameters"
        ]["optimized_output_policy"]
        == profile
    )
    del contract["optimized_output_policy"]
    contract_path.write_text(json.dumps(contract) + "\n")
    _reseal(product.directory)
    with pytest.raises(LRARefusal, match="policy"):
        read_lra_product(product.directory)


def test_witness_and_engine_manifest_cannot_be_downgraded_or_changed(
    tmp_path: Path,
) -> None:
    payload = request_fixture(tmp_path, "love")
    product = run_lra_request(
        payload, input_root=tmp_path, destination=tmp_path / "product"
    )
    root = product.directory
    contract_path = root / "numerical/result_contract.json"
    original = json.loads(contract_path.read_bytes())
    witness = original["effective_options"]
    assert witness == {
        "schema_version": "love-effective-options.v1",
        "method": "analytical",
        "max_ring": 1,
        "distance_weighting": "lsm unstable",
        "analytical_cover_policy": "clip-and-renormalize",
        "optimized_output_policy": None,
    }
    for key, value in (
        ("method", "optimized"),
        ("max_ring", True),
        ("distance_weighting", "gpm neutral"),
        ("analytical_cover_policy", "source-raw"),
    ):
        changed = json.loads(json.dumps(original))
        changed["effective_options"][key] = value
        contract_path.write_text(json.dumps(changed) + "\n")
        _reseal(root)
        with pytest.raises(LRARefusal, match="effective options"):
            read_lra_product(root)
    contract_path.write_text(json.dumps(original) + "\n")
    run_path = root / "numerical/run_manifest.json"
    run = json.loads(run_path.read_bytes())
    del run["parameters"]["effective_options_contract"]
    run_path.write_text(json.dumps(run) + "\n")
    downgraded = json.loads(json.dumps(original))
    downgraded["schema_version"] = "1.0.0"
    del downgraded["effective_options"]
    contract_path.write_text(json.dumps(downgraded) + "\n")
    _reseal(root)
    with pytest.raises(LRARefusal, match="run identity"):
        read_lra_product(root)
