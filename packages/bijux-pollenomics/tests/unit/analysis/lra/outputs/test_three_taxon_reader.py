"""Reopen a real native three-taxon product with a caller-trusted checker."""

from copy import deepcopy
from fractions import Fraction
import json
import os
from pathlib import Path
import shutil
import subprocess
from types import SimpleNamespace
from typing import Any

import pytest

from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.outputs import three_taxon_normalization
from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
    sample_weighting,
)


def test_reader_checks_real_three_taxon_product(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = Path(os.environ.get("BIJUX_BOKESJON_REPOSITORY", Path.cwd()))
    output = tmp_path / "comparison"
    result = sample_weighting.run(root, output, three_taxon_panel=True)
    panel = result["ancient_three_taxon_panel"]
    product = output / "three-taxon"
    digest = panel["manifest_sha256"]
    checker = tmp_path / "checker"
    calls: list[dict[str, Any]] = []

    def check(args: object, **kwargs: Any) -> SimpleNamespace:
        assert args == [str(checker)]
        payload = json.loads(kwargs["input"])
        calls.append(payload)
        weights = []
        for key in ("left", "middle", "right"):
            row = payload[key]
            weights.append(
                Fraction(
                    row["count"] * row["ppe_den"] * row["dep_den"],
                    row["ppe_num"] * row["dep_num"],
                )
            )
        assert [int(value * payload["total"] / sum(weights)) for value in weights] == [
            payload["first"],
            payload["second"],
            payload["third"],
        ]
        return SimpleNamespace(returncode=0, stdout=b"three-taxon-accepted\n")

    monkeypatch.setattr(subprocess, "run", check)
    ordinary = read_lra_product(product, expected_manifest_sha256=digest)
    checked = read_lra_product(
        product,
        expected_manifest_sha256=digest,
        normalization_source_root=root,
        three_taxon_normalization_checker=checker,
    )
    assert checked == ordinary
    assert len(calls) == 1
    assert [calls[0][key]["count"] for key in ("left", "middle", "right")] == [
        570,
        94,
        105,
    ]
    assert not hasattr(checked, "proof_verified")

    with pytest.raises(LRARefusal):
        read_lra_product(
            product,
            expected_manifest_sha256="0" * 64,
            normalization_source_root=root,
            three_taxon_normalization_checker=checker,
        )
    with pytest.raises(LRARefusal):
        read_lra_product(
            product,
            expected_manifest_sha256=digest,
            normalization_source_root=root,
            normalization_checker=checker,
            three_taxon_normalization_checker=checker,
        )

    copied_root = tmp_path / "source"
    request = json.loads((product / "request.json").read_bytes())
    for entry in request["evidence"]:
        destination = copied_root / entry["path"]
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / entry["path"], destination)
    raw = copied_root / request["evidence"][0]["path"]

    def mutate_source(args: object, **kwargs: Any) -> SimpleNamespace:
        response = check(args, **kwargs)
        with raw.open("ab") as stream:
            stream.write(b" ")
        return response

    monkeypatch.setattr(subprocess, "run", mutate_source)
    with pytest.raises(LRARefusal):
        read_lra_product(
            product,
            expected_manifest_sha256=digest,
            normalization_source_root=copied_root,
            three_taxon_normalization_checker=checker,
        )

    copied_product = tmp_path / "copied-product"
    shutil.copytree(product, copied_product)
    for relative in (
        "numerical/reconstruction.csv",
        "numerical/deposition_factors.csv",
        "manifest.json",
        "request.json",
    ):
        shutil.copytree(product, copied_product, dirs_exist_ok=True)

        def mutate_product(
            args: object, *, target: str = relative, **kwargs: Any
        ) -> SimpleNamespace:
            response = check(args, **kwargs)
            with (copied_product / target).open("ab") as stream:
                stream.write(b" ")
            return response

        monkeypatch.setattr(subprocess, "run", mutate_product)
        with pytest.raises(LRARefusal):
            read_lra_product(
                copied_product,
                expected_manifest_sha256=digest,
                normalization_source_root=root,
                three_taxon_normalization_checker=checker,
            )

    # Exercise binding to each represented input independently of the native
    # validator, which already refuses changed source-derived values.
    monkeypatch.setattr(
        three_taxon_normalization, "validate_request", lambda *args, **kwargs: None
    )
    for field in ("count", "taxon", "ppe"):
        altered = deepcopy(request)
        if field == "count":
            altered["regional"]["samples"][0]["counts"][0] += 1
        elif field == "taxon":
            altered["parameters"][0]["taxon"] = "different"
        else:
            altered["parameters"][0]["ppe"] *= 2
        with pytest.raises(ValueError):
            three_taxon_normalization.derive_three_taxon_witness(product, altered, root)

    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(
            returncode=0, stdout=b"three-taxon-accepted"
        ),
    )
    with pytest.raises(LRARefusal):
        read_lra_product(
            product,
            expected_manifest_sha256=digest,
            normalization_source_root=root,
            three_taxon_normalization_checker=checker,
        )


def test_checker_requires_source_and_retained_product_identity(tmp_path: Path) -> None:
    with pytest.raises(LRARefusal):
        read_lra_product(
            tmp_path, three_taxon_normalization_checker=tmp_path / "checker"
        )


def test_compiled_checker_reopens_real_product(tmp_path: Path) -> None:
    path = os.environ.get("BIJUX_LRA_THREE_TAXON_CHECKER")
    if not path:
        if os.environ.get("BIJUX_LRA_REQUIRE_THREE_TAXON") == "1":
            pytest.fail("Compiled three-taxon checker is required")
        pytest.skip("Compiled checker unavailable")
    root = Path(os.environ.get("BIJUX_BOKESJON_REPOSITORY", Path.cwd()))
    output = tmp_path / "comparison"
    result = sample_weighting.run(root, output, three_taxon_panel=True)
    read_lra_product(
        output / "three-taxon",
        expected_manifest_sha256=result["ancient_three_taxon_panel"]["manifest_sha256"],
        normalization_source_root=root,
        three_taxon_normalization_checker=Path(path),
    )
