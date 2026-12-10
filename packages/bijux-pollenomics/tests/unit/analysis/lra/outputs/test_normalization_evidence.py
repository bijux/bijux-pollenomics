"""Check source-bound two-taxon witness handling on an actual host product."""

from __future__ import annotations

from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys

import pytest

from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.outputs.normalization import (
    prepare_two_taxon_witness,
)
from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product


def test_normalization_evidence_requires_source_and_checker(tmp_path: Path) -> None:
    with pytest.raises(LRARefusal):
        read_lra_product(tmp_path, normalization_certificate=tmp_path / "witness.json")


def test_bokesjon_reader_checks_source_bound_normalization_witness(
    tmp_path: Path,
) -> None:
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
        sample_weighting,
    )

    selected = os.environ.get("BIJUX_BOKESJON_REPOSITORY")
    if selected is None:
        if os.environ.get("GITHUB_ACTIONS") == "true":
            pytest.fail("Retained Bokesjon source checkout is required in CI")
        pytest.skip("Retained Bokesjon source checkout was not selected")
    root = Path(selected)
    selected_checker = os.environ.get("BIJUX_LRA_NORMALIZATION_CHECKER")
    if selected_checker is None:
        if os.environ.get("GITHUB_ACTIONS") == "true":
            pytest.fail("Same-job normalization checker is required in CI")
        # Local test double exercises reader binding; it is not proof evidence.
        checker = tmp_path / "checker"
        checker.write_text(
            f"#!{sys.executable}\nimport sys\nsys.stdin.read()\nprint('accepted')\n"
        )
        checker.chmod(0o755)
    else:
        checker = Path(selected_checker)

    output = tmp_path / "comparison"
    result = sample_weighting.run(root, output, normalization_checker=checker)
    pooled = output / "pooled"
    digest = result["products"][0]["manifest_sha256"]
    witness = prepare_two_taxon_witness(
        pooled, expected_manifest_sha256=digest, input_root=root
    )
    assert witness["taxa"] == ["Betula", "Ulmus"]
    assert witness["counts"] == [570, 105]
    assert witness["native_source"]["sample_ids"] == [552419, 552422, 552421]
    assert (
        witness["check"]["first"] + witness["check"]["second"]
        == witness["check"]["total"]
    )
    path = tmp_path / "witness.json"
    path.write_text(json.dumps(witness))
    assert json.loads((output / "normalization-witness.json").read_bytes()) == witness
    assert (
        result["normalization_witness_sha256"]
        == hashlib.sha256(
            (output / "normalization-witness.json").read_bytes()
        ).hexdigest()
    )

    def read(product: Path = pooled, source_root: Path = root) -> object:
        return read_lra_product(
            product,
            expected_manifest_sha256=digest,
            normalization_certificate=path,
            normalization_source_root=source_root,
            normalization_checker=checker,
        )

    verified = read()
    assert not hasattr(verified, "verified_normalization")
    rejecting = tmp_path / "rejecting-checker"
    rejecting.write_text(
        f"#!{sys.executable}\nimport sys\nsys.stdin.read()\nsys.exit(1)\n"
    )
    rejecting.chmod(0o755)
    with pytest.raises(LRARefusal):
        read_lra_product(
            pooled,
            expected_manifest_sha256=digest,
            normalization_certificate=path,
            normalization_source_root=root,
            normalization_checker=rejecting,
        )
    failed_output = tmp_path / "rejected-comparison"
    with pytest.raises(LRARefusal):
        sample_weighting.run(root, failed_output, normalization_checker=rejecting)
    assert not (failed_output / "result.json").exists()
    for mutate in (
        "numerator",
        "total",
        "axis",
        "owner",
        "method",
        "source",
        "product",
        "boolean",
    ):
        bad = deepcopy(witness)
        if mutate == "numerator":
            bad["check"]["first"] += 1
        elif mutate == "total":
            bad["check"]["total"] += 1
        elif mutate == "axis":
            bad["taxa"].reverse()
        elif mutate == "owner":
            bad["native_source"]["sample_ids"][0] += 1
        elif mutate == "method":
            bad["method_profile"] = "other"
        elif mutate == "source":
            bad["raw_source_sha256"] = "0" * 64
        elif mutate == "product":
            bad["product_manifest_sha256"] = "0" * 64
        else:
            bad["check"]["scale"] = True
        path.write_text(json.dumps(bad))
        with pytest.raises(LRARefusal):
            read()
    path.write_text('{"schema_version":"a","schema_version":"b"}')
    with pytest.raises(LRARefusal):
        read()
    path.write_text(json.dumps(witness))
    with pytest.raises(LRARefusal):
        read(output / str(witness["native_source"]["sample_ids"][0]))
    modified = tmp_path / "modified-product"
    shutil.copytree(pooled, modified)
    with (modified / "numerical/deposition_factors.csv").open("a") as stream:
        stream.write("\n")
    with pytest.raises(LRARefusal):
        read(modified)
    source = tmp_path / "source"
    request = json.loads((pooled / "request.json").read_bytes())
    for relative in {row["path"] for row in request["evidence"]}:
        src = root / relative
        dest = source / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
    raw = source / next(
        row["path"] for row in request["evidence"] if row["role"] == "raw_snapshot"
    )
    before = hashlib.sha256(raw.read_bytes()).hexdigest()
    with raw.open("ab") as stream:
        stream.write(b" ")
    assert hashlib.sha256(raw.read_bytes()).hexdigest() != before
    with pytest.raises(LRARefusal):
        read(source_root=source)


@pytest.mark.parametrize("case", ["multiple_samples", "inexact_integer"])
def test_exact_witness_admission_refuses_unrepresented_source(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    from bijux_pollenomics.analysis.lra.outputs import normalization

    monkeypatch.setattr(normalization, "validate_request", lambda *_a, **_k: None)
    request: dict[str, object] = {
        "schema_version": "lra-point-reveals-request.v1",
        "operation": "reveals",
        "data_kind": "source_observations",
        "configuration": {"reveals": {"stochastic": False}},
        "taxa": ["A", "B"],
        "regional": {"samples": [{"counts": [2**53 + 1, 1]}]},
    }
    if case == "multiple_samples":
        request["regional"] = {"samples": [{"counts": [1, 1]}, {"counts": [1, 1]}]}
    with pytest.raises(ValueError):
        normalization._derive(tmp_path, "a" * 64, {}, request, tmp_path)
