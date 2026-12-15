"""Check source-bound two-taxon witness handling on an actual host product."""

from __future__ import annotations

from copy import deepcopy
import csv
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any

import pytest

from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.outputs.normalization import (
    prepare_two_taxon_witness,
)
from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product


def test_normalization_evidence_requires_source_and_checker(tmp_path: Path) -> None:
    with pytest.raises(LRARefusal):
        read_lra_product(tmp_path, normalization_certificate=tmp_path / "witness.json")


def test_weight_payload_preserves_binary64_factors() -> None:
    from bijux_pollenomics.analysis.lra.outputs.normalization import _weighted_payload

    payload = _weighted_payload(
        {
            "counts": [9, 1],
            "ppe_binary64": [(2.0).hex(), (1.0).hex()],
            "deposition_binary64": [(1.0).hex(), (1.0).hex()],
            "check": {"first": 9, "second": 2, "total": 11},
        }
    )
    assert payload["left"] == {
        "count": 9,
        "ppe_num": 2,
        "ppe_den": 1,
        "dep_num": 1,
        "dep_den": 1,
    }
    assert payload["right"]["count"] == 1


def test_decimal_bound_payload_preserves_the_csv_decimal_token() -> None:
    from bijux_pollenomics.analysis.lra.outputs.normalization import (
        _decimal_bound_payload,
    )

    assert _decimal_bound_payload("51.947", 9, 11) == {
        "observed_num": 51947,
        "observed_den": 1000,
        "weight_num": 9,
        "weight_total": 11,
    }
    assert _decimal_bound_payload("-0.000", 0, 1)["observed_num"] == 0
    for invalid in ("NaN", "Infinity", "-0.0001", "100.001", "1e9999", "x"):
        with pytest.raises(ValueError):
            _decimal_bound_payload(invalid, 9, 11)


def test_bokesjon_reader_checks_source_bound_normalization_witness(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
        sample_contributions,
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

    pinned_bytes = sample_contributions._pinned_bytes

    def boke_only(path: Path, size: int, digest: str) -> bytes:
        assert path.name != sample_contributions.SOURCES["KRAG"][0]
        return pinned_bytes(path, size, digest)

    monkeypatch.setattr(sample_contributions, "_pinned_bytes", boke_only)
    original_open = Path.open
    krag_path = root / "data/neotoma/raw/neotoma_pollen_dataset_downloads/part-005.json"

    def without_krag(path: Path, *args: Any, **kwargs: Any) -> Any:
        if path == krag_path:
            raise FileNotFoundError(path)
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", without_krag)
    weighted_selected = os.environ.get("BIJUX_LRA_WEIGHTED_CHECKER")
    if weighted_selected is None:
        if os.environ.get("GITHUB_ACTIONS") == "true":
            pytest.fail("Same-job weighted checker is required in CI")
        weighted_checker = tmp_path / "weighted-checker"
        weighted_checker.write_text(
            f"#!{sys.executable}\n"
            "import json, sys\n"
            "w=json.load(sys.stdin); a=w['left']; b=w['right']\n"
            "left=w['first']*b['count']*b['ppe_den']*b['dep_den']*a['ppe_num']*a['dep_num']\n"
            "right=w['second']*a['count']*a['ppe_den']*a['dep_den']*b['ppe_num']*b['dep_num']\n"
            "assert left == right and w['total'] == w['first']+w['second'] > 0\n"
            "print('weighted-accepted')\n"
        )
        weighted_checker.chmod(0o755)
    else:
        weighted_checker = Path(weighted_selected)
    decimal_selected = os.environ.get("BIJUX_LRA_DECIMAL_CHECKER")
    if decimal_selected is None:
        if os.environ.get("GITHUB_ACTIONS") == "true":
            pytest.fail("Same-job decimal residual checker is required in CI")
        decimal_checker = tmp_path / "decimal-checker"
        decimal_checker.write_text(
            f"#!{sys.executable}\n"
            "import json, sys\n"
            "data=json.load(sys.stdin); batch=isinstance(data, list); values=data if batch else [data]\n"
            "verdicts=[w['observed_den']>0 and w['weight_total']>0 and w['weight_num']<=w['weight_total'] and 2000*abs(w['observed_num']*w['weight_total']-100*w['weight_num']*w['observed_den'])<=w['observed_den']*w['weight_total'] for w in values]\n"
            "if batch: print(json.dumps({'kind':'decimal-residual-verdicts','verdicts':verdicts}))\n"
            "else: print('decimal-residual-accepted' if verdicts[0] else 'rejected')\n"
            "sys.exit(0 if batch or verdicts[0] else 1)\n"
        )
        decimal_checker.chmod(0o755)
    else:
        decimal_checker = Path(decimal_selected)
    output = tmp_path / "comparison"
    captured: list[dict[str, Any]] = []
    original_run = subprocess.run

    def capture(*args: Any, **kwargs: Any) -> Any:
        if args and args[0] == [str(decimal_checker)]:
            captured.extend(json.loads(kwargs["input"]))
        return original_run(*args, **kwargs)

    with monkeypatch.context() as context:
        context.setattr(subprocess, "run", capture)
        result = sample_weighting.run(
            root,
            output,
            normalization_checker=checker,
            weighted_normalization_checker=weighted_checker,
            decimal_residual_checker=decimal_checker,
        )
    assert len(captured) == 8
    mutations = []
    for payload in captured:
        token = Fraction(payload["observed_num"], payload["observed_den"])
        for delta in (Fraction(1, 1000), Fraction(-1, 1000)):
            changed = token + delta
            mutations.append(
                {
                    **payload,
                    "observed_num": changed.numerator,
                    "observed_den": changed.denominator,
                }
            )
    for index in range(0, len(captured), 2):
        mutations.append(
            {**captured[index], "weight_num": captured[index + 1]["weight_num"]}
        )
    response = original_run(
        [str(decimal_checker)],
        input=json.dumps(mutations).encode(),
        capture_output=True,
        timeout=15,
        check=False,
    )
    assert response.returncode == 0
    assert json.loads(response.stdout) == {
        "kind": "decimal-residual-verdicts",
        "verdicts": [False] * len(mutations),
    }
    if decimal_selected is not None:
        for batch, verdicts in (
            ([captured[0], mutations[0]], [True, False]),
            ([captured[0]] * 256, [True] * 256),
        ):
            result_batch = original_run(
                [str(decimal_checker)],
                input=json.dumps(batch).encode(),
                capture_output=True,
                timeout=15,
                check=False,
            )
            assert result_batch.returncode == 0
            assert json.loads(result_batch.stdout) == {
                "kind": "decimal-residual-verdicts",
                "verdicts": verdicts,
            }
        for invalid_batch in (
            [],
            [captured[0]] * 257,
            [captured[0], {"weight_num": 1}],
        ):
            refused = original_run(
                [str(decimal_checker)],
                input=json.dumps(invalid_batch).encode(),
                capture_output=True,
                timeout=15,
                check=False,
            )
            assert (refused.returncode, refused.stdout) == (1, b"rejected\n")
        legacy = original_run(
            [str(decimal_checker)],
            input=json.dumps(captured[0]).encode(),
            capture_output=True,
            timeout=15,
            check=False,
        )
        assert (legacy.returncode, legacy.stdout) == (0, b"decimal-residual-accepted\n")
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
    shares = []
    for product_index, product in enumerate(result["products"]):
        label = product["label"]
        witness_file = output / (
            "normalization-witness.json"
            if label == "pooled"
            else f"normalization-witness-{label}.json"
        )
        assert (
            result["normalization_witnesses_sha256"][label]
            == hashlib.sha256(witness_file.read_bytes()).hexdigest()
        )
        item = json.loads(witness_file.read_bytes())
        checked = item["check"]
        shares.append(100 * Fraction(checked["first"], checked["total"]))
        with (output / label / "numerical/reconstruction.csv").open(
            newline=""
        ) as stream:
            reported = list(csv.DictReader(stream))
        assert len(reported) == 1
        for axis, (taxon, numerator) in enumerate(
            zip(item["taxa"], (checked["first"], checked["second"]), strict=True)
        ):
            error = abs(
                Fraction(reported[0][f"{taxon}.mean"])
                - 100 * Fraction(numerator, checked["total"])
            )
            assert error <= Fraction(1, 2000)
            token = Fraction(reported[0][f"{taxon}.mean"])
            assert captured[2 * product_index + axis] == {
                "observed_num": token.numerator,
                "observed_den": token.denominator,
                "weight_num": numerator,
                "weight_total": checked["total"],
            }
        read_lra_product(
            output / label,
            expected_manifest_sha256=product["manifest_sha256"],
            normalization_certificate=witness_file,
            normalization_source_root=root,
            normalization_checker=checker,
            weighted_normalization_checker=weighted_checker,
            decimal_residual_checker=decimal_checker,
        )
    equal = sum(shares[1:], Fraction()) / 3
    assert result["pooled_betula_percent"] == float(shares[0])
    assert result["individual_betula_percent"] == list(map(float, shares[1:]))
    assert result["equal_sample_betula_percent"] == float(equal)
    assert result["difference_pp"] == float(equal - shares[0])

    def corrupt_individual(*args: Any, **kwargs: Any) -> object:
        certificate = kwargs.get("normalization_certificate")
        if isinstance(certificate, Path) and certificate.name == (
            "normalization-witness-552422.json"
        ):
            changed = json.loads(certificate.read_bytes())
            changed["native_source"]["sample_ids"][0] = 552419
            certificate.write_text(json.dumps(changed))
        return read_lra_product(*args, **kwargs)

    with monkeypatch.context() as context:
        context.setattr(sample_weighting, "read_lra_product", corrupt_individual)
        refused_output = tmp_path / "substituted-owner"
        with pytest.raises(LRARefusal):
            sample_weighting.run(root, refused_output, normalization_checker=checker)
        assert not (refused_output / "result.json").exists()

    def corrupt_earlier(*args: Any, **kwargs: Any) -> object:
        certificate = kwargs.get("normalization_certificate")
        if isinstance(certificate, Path) and certificate.name == (
            "normalization-witness-552421.json"
        ):
            (certificate.parent / "normalization-witness.json").write_text("{}")
        return read_lra_product(*args, **kwargs)

    with monkeypatch.context() as context:
        context.setattr(sample_weighting, "read_lra_product", corrupt_earlier)
        refused_output = tmp_path / "changed-after-check"
        with pytest.raises(ValueError, match="witness changed"):
            sample_weighting.run(root, refused_output, normalization_checker=checker)
        assert not (refused_output / "result.json").exists()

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
    with pytest.raises(LRARefusal):
        read_lra_product(
            pooled,
            expected_manifest_sha256=digest,
            normalization_certificate=path,
            normalization_source_root=root,
            normalization_checker=checker,
            weighted_normalization_checker=checker,
        )
    with pytest.raises(LRARefusal):
        read_lra_product(
            pooled,
            expected_manifest_sha256=digest,
            normalization_certificate=path,
            normalization_source_root=root,
            normalization_checker=checker,
            weighted_normalization_checker=weighted_checker,
            decimal_residual_checker=checker,
        )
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


@pytest.mark.parametrize(
    ("returncode", "output"),
    [
        (1, b'{"kind":"decimal-residual-verdicts","verdicts":[true,true]}'),
        (0, b"decimal-residual-accepted\n"),
        (0, b"not json"),
        (
            0,
            b'{"kind":"wrong","kind":"decimal-residual-verdicts","verdicts":[true,true]}',
        ),
        (0, b'{"kind":"wrong","verdicts":[true,true]}'),
        (0, b'{"kind":"decimal-residual-verdicts","verdicts":[true]}'),
        (0, b'{"kind":"decimal-residual-verdicts","verdicts":[true,false]}'),
        (0, b'{"kind":"decimal-residual-verdicts","verdicts":[true,1]}'),
        (0, b'{"kind":"decimal-residual-verdicts","verdicts":[true,true],"extra":0}'),
    ],
)
def test_decimal_verdict_receipt_refuses_ambiguous_results(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, returncode: int, output: bytes
) -> None:
    from bijux_pollenomics.analysis.lra.outputs import normalization

    expected = {"taxa": ["A", "B"], "check": {"first": 1, "second": 1, "total": 2}}
    monkeypatch.setattr(normalization, "_derive", lambda *args: expected)
    monkeypatch.setattr(normalization, "_weighted_payload", lambda *args: {})
    monkeypatch.setattr(normalization, "validate_request", lambda *args, **kwargs: None)
    numerical = tmp_path / "numerical"
    numerical.mkdir()
    (numerical / "reconstruction.csv").write_text("A.mean,B.mean\n50,50\n")

    def run(args: Any, **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        checker = str(args[0])
        if checker == "normalization":
            return subprocess.CompletedProcess(args, 0, b"accepted\n", b"")
        if checker == "weighted":
            return subprocess.CompletedProcess(args, 0, b"weighted-accepted\n", b"")
        assert checker == "decimal"
        return subprocess.CompletedProcess(args, returncode, output, b"")

    monkeypatch.setattr(subprocess, "run", run)
    with pytest.raises(ValueError, match="Decimal residual checker"):
        normalization.verify_two_taxon_witness(
            tmp_path,
            "digest",
            {},
            {},
            tmp_path,
            expected,
            Path("normalization"),
            Path("weighted"),
            Path("decimal"),
        )
