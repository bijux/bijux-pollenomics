"""Reopen point products against source bytes without inventing approval."""

from __future__ import annotations

from pathlib import Path

import pytest

from bijux_pollenomics.analysis.lra.api import run_lra_request
from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product
from tests.unit.analysis.lra.inputs.test_point_age_request import source_request
from tests.unit.analysis.lra.outputs.test_point_request_contract import _reseal


@pytest.mark.parametrize("change", ["taxon", "count", "site", "missing_root"])
def test_native_source_readback_refuses_changed_or_missing_evidence(
    tmp_path: Path, change: str
) -> None:
    source = tmp_path / "source"
    source.mkdir()
    request = source_request(source)
    product = run_lra_request(
        request, input_root=source, destination=tmp_path / "product"
    )
    actual = read_lra_product(
        product.directory,
        expected_manifest_sha256=product.manifest_sha256,
        native_source_input_root=source,
    )
    assert actual.native_source_identity == "verified_retained_native_correspondence"
    assert (
        actual.regional_parameter_identity
        == "not_verified_requires_separate_typed_input_check"
    )
    if change == "missing_root":
        with pytest.raises(LRARefusal):
            read_lra_product(
                product.directory, native_source_input_root=tmp_path / "missing"
            )
        return
    sample = request["regional"]["samples"][0]
    if change == "taxon":
        sample["native_source"]["taxon_ids"].reverse()
    elif change == "count":
        sample["counts"] = [59, 40]
    else:
        sample["site_id"] = "8"
    digest = _reseal(product.directory, request)
    assert (
        read_lra_product(
            product.directory, expected_manifest_sha256=digest
        ).native_source_identity
        == "not_verified"
    )
    with pytest.raises(LRARefusal):
        read_lra_product(
            product.directory,
            expected_manifest_sha256=digest,
            native_source_input_root=source,
        )


def test_native_source_check_rejects_synthetic_profile(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    request = source_request(source)
    request["data_kind"] = "synthetic"
    del request["regional"]["samples"][0]["native_source"]
    product = run_lra_request(
        request, input_root=source, destination=tmp_path / "product"
    )
    with pytest.raises(LRARefusal, match="unavailable for this profile"):
        read_lra_product(product.directory, native_source_input_root=source)
