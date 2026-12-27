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
