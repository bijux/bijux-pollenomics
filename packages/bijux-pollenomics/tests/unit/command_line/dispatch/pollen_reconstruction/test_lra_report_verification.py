"""Exercise saved-report verification through the actual command entry point."""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any
import warnings

import pandas as pd
import pytest

from bijux_pollenomics.analysis.lra.api import run_lra_request
from tests.unit.analysis.lra.inputs.test_point_age_request import source_request
from tests.unit.analysis.lra.outputs.test_point_request_contract import _reseal
from tests.unit.reporting.lra_products.support import (
    encoded,
    geometry_fixture,
    product_fixture,
    sha,
)


def _arguments(
    root: Path, product: Path, request: dict[str, Any], output: str
) -> list[str]:
    geometry = geometry_fixture(product, request)
    geometry["sites"] = []
    path = root / "geometry.json"
    path.write_bytes(encoded(geometry))
    return [
        "render-lra-report",
        str(product),
        "--expected-manifest-sha256",
        sha((product / "manifest.json").read_bytes()),
        "--geometry",
        str(path),
        "--expected-geometry-sha256",
        sha(path.read_bytes()),
        "--output",
        str(root / output),
    ]


def _run(
    arguments: list[str], *, compatible_python: Path | None = None
) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env.update(PYTHONDONTWRITEBYTECODE="1", OPENBLAS_NUM_THREADS="1")
    if compatible_python is not None:
        compatible_python.mkdir(exist_ok=True)
        (compatible_python / "sitecustomize.py").write_text(
            "import warnings\n"
            "with warnings.catch_warnings():\n"
            "    warnings.simplefilter('ignore')\n"
            "    import pandas as pd\n"
            "    pd.options.future.infer_string = False\n"
        )
        env["PYTHONPATH"] = (
            str(compatible_python) + os.pathsep + env.get("PYTHONPATH", "")
        )
    return subprocess.run(
        [sys.executable, "-m", "bijux_pollenomics", *arguments],
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )


@pytest.fixture(scope="module")
def native_seed(
    tmp_path_factory: pytest.TempPathFactory,
) -> tuple[Path, Path, dict[str, Any]]:
    root = tmp_path_factory.mktemp("native-source")
    source = root / "source"
    source.mkdir()
    request = source_request(source)
    # This retained typed-identity profile requires compatible pandas inference.
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        with pd.option_context("future.infer_string", False):
            product = run_lra_request(
                request, input_root=source, destination=root / "product"
            )
    return product.directory, source, request


@pytest.fixture
def native_product(
    tmp_path: Path, native_seed: tuple[Path, Path, dict[str, Any]]
) -> tuple[Path, Path, dict[str, Any]]:
    product, source, request = native_seed
    return (
        shutil.copytree(product, tmp_path / "product"),
        shutil.copytree(source, tmp_path / "source"),
        json.loads(json.dumps(request)),
    )


def test_real_cli_verified_and_exploratory_scopes(
    tmp_path: Path, native_product: tuple[Path, Path, dict[str, Any]]
) -> None:
    product, source, request = native_product
    verified = _run(
        _arguments(tmp_path, product, request, "verified")
        + [
            "--require-verified-regional-parameters",
            "--native-source-input-root",
            str(source),
        ],
        compatible_python=tmp_path / "compatible-python",
    )
    assert verified.returncode == 0, (verified.stdout, verified.stderr)
    result = json.loads(verified.stdout)
    account = json.loads((tmp_path / "verified" / "manifest.json").read_bytes())
    assert (
        result["scientific_acceptance"]
        == account["scientific_acceptance"]
        == "not_evaluated"
    )
    assert account["regional_parameter_identity"] == "verified_typed_parameter_identity"
    assert (
        account["native_source_identity"] == "verified_retained_native_correspondence"
    )
    assert account["publication_authorized"] is False
    page = (tmp_path / "verified" / "index.html").read_text()
    assert (
        "not source-use authorization" in page
        and "does not authenticate source data" in page
    )

    exploratory = _run(_arguments(tmp_path, product, request, "exploratory"))
    assert exploratory.returncode == 0, (exploratory.stdout, exploratory.stderr)
    account = json.loads((tmp_path / "exploratory" / "manifest.json").read_bytes())
    assert account["native_source_identity"] == "not_verified"
    assert (
        account["regional_parameter_identity"]
        == "not_verified_requires_separate_typed_input_check"
    )
    assert account["scientific_acceptance"] == "not_evaluated"


def test_real_cli_native_check_does_not_claim_parameter_verification(
    tmp_path: Path, native_product: tuple[Path, Path, dict[str, Any]]
) -> None:
    product, source, request = native_product
    result = _run(
        _arguments(tmp_path, product, request, "native-only")
        + ["--native-source-input-root", str(source)]
    )
    assert result.returncode == 0, (result.stdout, result.stderr)
    account = json.loads((tmp_path / "native-only" / "manifest.json").read_bytes())
    assert (
        account["native_source_identity"] == "verified_retained_native_correspondence"
    )
    assert (
        account["regional_parameter_identity"]
        == "not_verified_requires_separate_typed_input_check"
    )
    assert account["publication_authorized"] is False


@pytest.mark.parametrize("mutation", ["missing", "altered"])
def test_real_cli_refuses_unavailable_or_changed_source(
    tmp_path: Path, native_product: tuple[Path, Path, dict[str, Any]], mutation: str
) -> None:
    product, source, request = native_product
    arguments = _arguments(tmp_path, product, request, "refused")
    if mutation == "missing":
        source = tmp_path / "missing"
    else:
        path = source / "raw_snapshot.txt"
        path.write_bytes(path.read_bytes() + b" ")
    result = _run(arguments + ["--native-source-input-root", str(source)])
    assert result.returncode == 2, (result.stdout, result.stderr)
    refusal = json.loads(result.stdout)
    assert refusal["status"] == "refused" and "raw_snapshot" in refusal["detail"]
    assert not (tmp_path / "refused").exists()


def test_real_cli_refuses_resealed_parameter_mismatch(
    tmp_path: Path, native_product: tuple[Path, Path, dict[str, Any]]
) -> None:
    product, _, request = native_product
    request["parameters"][0]["ppe"] *= 1.5
    _reseal(product, request)
    result = _run(
        _arguments(tmp_path, product, request, "refused")
        + ["--require-verified-regional-parameters"],
        compatible_python=tmp_path / "compatible-python",
    )
    assert result.returncode == 2, (result.stdout, result.stderr)
    assert "Typed parameter digest differs" in json.loads(result.stdout)["detail"]
    assert not (tmp_path / "refused").exists()


def test_real_cli_refuses_native_check_for_unsupported_synthetic_product(
    tmp_path: Path,
) -> None:
    product, request = product_fixture(tmp_path, operation="reveals")
    result = _run(
        _arguments(tmp_path, product, request, "refused")
        + ["--native-source-input-root", str(tmp_path)]
    )
    assert result.returncode == 2, (result.stdout, result.stderr)
    assert "unavailable for this profile" in json.loads(result.stdout)["detail"]
    assert not (tmp_path / "refused").exists()


def test_real_cli_refuses_missing_parameter_witness(
    tmp_path: Path, native_product: tuple[Path, Path, dict[str, Any]]
) -> None:
    product, _, request = native_product
    scientific_path = product / "scientific_manifest.json"
    scientific = json.loads(scientific_path.read_bytes())
    del scientific["parameters"]["typed_input_identity"]
    scientific_path.write_bytes(encoded(scientific))
    run_manifest = product / "numerical" / "run_manifest.json"
    run_manifest.write_bytes(encoded(scientific))
    checksums_path = product / "numerical" / "checksums.json"
    checksums = json.loads(checksums_path.read_bytes())
    checksums["run_manifest.json"] = {
        "sha256": sha(run_manifest.read_bytes()),
        "bytes": run_manifest.stat().st_size,
    }
    checksums_path.write_bytes(encoded(checksums))
    _reseal(product, request)
    result = _run(
        _arguments(tmp_path, product, request, "refused")
        + ["--require-verified-regional-parameters"]
    )
    assert result.returncode == 2, (result.stdout, result.stderr)
    assert (
        "Typed parameter identity witness is unavailable"
        in json.loads(result.stdout)["detail"]
    )
    assert not (tmp_path / "refused").exists()


@pytest.mark.parametrize("identity", ["product", "geometry"])
def test_real_cli_refuses_changed_expected_digest(
    tmp_path: Path, native_product: tuple[Path, Path, dict[str, Any]], identity: str
) -> None:
    product, _, request = native_product
    arguments = _arguments(tmp_path, product, request, "refused")
    option = (
        "--expected-manifest-sha256"
        if identity == "product"
        else "--expected-geometry-sha256"
    )
    arguments[arguments.index(option) + 1] = "0" * 64
    result = _run(arguments)
    assert result.returncode == 2, (result.stdout, result.stderr)
    refusal = json.loads(result.stdout)
    assert refusal["reason_code"] == "changed_presentation_input"
    assert ("manifest.json" if identity == "product" else "geometry.json") in refusal[
        "detail"
    ]
    assert not (tmp_path / "refused").exists()
