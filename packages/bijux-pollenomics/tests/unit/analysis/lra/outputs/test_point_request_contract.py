"""Point-age contracts reject resealed disagreements in the retained product."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
from typing import Any

import pytest

from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.outputs.contracts import request_metadata
from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product
from bijux_pollenomics.core.repository import find_repository_root


def _encoded(value: object) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


def _digest(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _reseal(product: Path, request: dict[str, Any]) -> str:
    manifest = json.loads((product / "manifest.json").read_bytes())
    (product / "request.json").write_bytes(_encoded(request))
    identity = _digest(_encoded(request).rstrip(b"\n"))
    manifest.update(request_metadata(request))
    manifest["request_sha256"] = identity
    manifest["scientific_identity"]["request_sha256"] = identity
    manifest["scientific_content_sha256"] = _digest(
        _encoded(manifest["scientific_identity"])
    )
    manifest["files"] = {
        path.relative_to(product).as_posix(): _digest(path.read_bytes())
        for path in product.rglob("*")
        if path.is_file() and path.name != "manifest.json"
    }
    (product / "manifest.json").write_bytes(_encoded(manifest))
    return _digest((product / "manifest.json").read_bytes())


@pytest.mark.parametrize(
    "case", ["upper", "sample_axis", "taxon_axis", "bounds", "denominator"]
)
def test_resealed_native_point_disagreements_are_refused(
    tmp_path: Path, case: str
) -> None:
    source = (
        find_repository_root(__file__)
        / "reports/science/pollen-reconstruction/bussjosjon-point-reveals/product"
    )
    product = tmp_path / "product"
    shutil.copytree(source, product)
    read_lra_product(product)
    request = json.loads((product / "request.json").read_bytes())
    sample = request["regional"]["samples"][0]
    if case == "upper":
        sample["age_points_bp"][0] = 100
    elif case == "sample_axis":
        sample["age_points_bp"].pop()
    elif case == "taxon_axis":
        sample["native_source"]["taxon_ids"].pop()
    elif case == "bounds":
        sample["age_bounds_status"] = "reported"
        sample["reported_age_bounds_bp"] = [[2, 1], [2, 3]]
    else:
        sample["native_source"]["full_pollen_nisp"] = 5
    digest = _reseal(product, request)
    with pytest.raises(LRARefusal):
        read_lra_product(product, expected_manifest_sha256=digest)
