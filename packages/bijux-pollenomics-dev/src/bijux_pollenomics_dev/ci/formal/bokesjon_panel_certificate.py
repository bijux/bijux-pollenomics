"""Check a reopened Bökesjön panel under the existing governed formal build."""

from hashlib import sha256
from fractions import Fraction
import json
import os
from pathlib import Path
import subprocess
from typing import Any

from bijux_pollenomics.analysis.lra.outputs import reading, three_taxon_normalization
from bijux_pollenomics.core.filesystem import read_regular_file

from ...source_completion.pollen_reconstruction.bokesjon_pilot import (
    ancient_three_taxon,
    panel_witness,
    sample_contributions,
    sample_weighting,
)
from . import gate

THEOREM = "Pollenomics.SourcePanel.checked_composition"
STATEMENT = "Tests/Methods/REVEALS/SourcePanelStatement.lean"
STATEMENT_SHA256 = "df66bc58301c1063d00211b9208ee249fcb46870d04a34165e95e272266587c2"
CHECKER = ".lake/build/bin/three-taxon-normalization-checker"
BUILD_RECEIPT = ".formal-gate-build.json"
AUDIT_RECEIPT = ".formal-gate-audits.json"
SCOPE = (
    "The selected same-worktree formal build covers the represented Bokesjon owner "
    "roster, paired half-open age membership, conservation of three-taxon counts "
    "and reported values under the retained static-basin request and represented "
    "factors. It leaves acquisition, rights grants, host parsing, binary loading, "
    "floating-point physics, chronology truth and vegetation interpretation open."
)


def encode(payload: dict[str, Any]) -> bytes:
    """Serialize a scoped certificate with a canonical identity."""
    return (
        json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n"
    ).encode()


def _digest(path: Path) -> str:
    if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError(
            f"Bokesjon certificate requires a regular, singly linked input: {path}"
        )
    return gate._digest_file(path)


def _installation(repository: Path, build: Path) -> dict[str, Any]:
    if repository != gate.ROOT:
        raise ValueError(
            "Bokesjon formal build and reopening require the same checkout"
        )
    gate.validate_checker_loader_environment(build, os.environ)
    gate.validate_audit_receipt(repository / "formal", build)
    actors = [
        Path(__file__),
        Path(reading.__file__),
        Path(three_taxon_normalization.__file__),
        Path(ancient_three_taxon.__file__),
        Path(panel_witness.__file__),
        Path(sample_contributions.__file__),
        Path(sample_weighting.__file__),
    ]
    if any(
        path.resolve() != path or not path.is_relative_to(repository / "packages")
        for path in actors
    ):
        raise ValueError("Bokesjon source consumer actor belongs to another checkout")
    checker = build / CHECKER
    if not os.access(checker, os.X_OK):
        raise ValueError("Bokesjon governed checker is not executable")
    return {
        "operator_sha256": {
            str(path.relative_to(repository)): _digest(path) for path in actors
        },
        "build_receipt_sha256": _digest(build / BUILD_RECEIPT),
        "audit_receipt_sha256": _digest(build / AUDIT_RECEIPT),
        "statement_source_sha256": _digest(build / STATEMENT),
        "checker_sha256": _digest(checker),
        "toolchain": gate.toolchain_identity(build),
    }


def _statement(build: Path) -> str:
    observed = subprocess.run(
        ["lake", "env", "lean", *gate.LEAN_STRICT_FLAGS, STATEMENT],
        cwd=build,
        capture_output=True,
        check=True,
        timeout=30,
    ).stdout
    if sha256(observed).hexdigest() != STATEMENT_SHA256:
        raise ValueError(
            "Bokesjon elaborated proposition differs from the reviewed statement"
        )
    return observed.decode()


def _labeled_result(product: Path, projection: dict[str, Any]) -> bytes:
    """Bind the producer's source notice and displayed panel to the reopened product."""
    raw = read_regular_file(product.parent / "result.json", max_bytes=4 * 1024 * 1024)
    result = json.loads(raw)
    panel = result["ancient_three_taxon_panel"]
    witness = projection["witness"]
    normalization = witness["normalization"]
    expected_shares = [
        Fraction(
            normalization[f"share_{index}"]["num"],
            normalization[f"share_{index}"]["den"],
        )
        for index in range(3)
    ]
    if (
        result["source_terms"] != sample_weighting.PUBLIC_SOURCE_TERMS
        or result["source_attribution"] != sample_weighting.PUBLIC_SOURCE_ATTRIBUTION
        or result["source_sha256"] != projection["source"]["sha256"]
        or result["source_sample_ids"] != [row["sample"] for row in witness["counts"]]
        or result["source_panel_counts"]
        != [[row["first"], row["third"]] for row in witness["counts"]]
        or result["full_reported_pollen_nisp"] != witness["observed"]
        or result["two_taxon_panel_nisp"]
        != sum(row["first"] + row["third"] for row in witness["counts"])
        or panel["manifest_sha256"] != projection["product"]["manifest_sha256"]
        or panel["taxa"] != ["Betula", "Fraxinus", "Ulmus"]
        or panel["sample_ids"] != [row["sample"] for row in witness["counts"]]
        or panel["counts"]
        != [normalization[key]["count"] for key in ("left", "middle", "right")]
        or panel["panel_nisp"] != sum(panel["counts"])
        or panel["full_pollen_nisp"] != witness["observed"]
        or panel["outside_panel_nisp"] != witness["observed"] - panel["panel_nisp"]
        or panel["host_percent"]
        != [float(value) for value in projection["product"]["reported_decimals"]]
        or [Fraction(value) for value in panel["exact_percent"]] != expected_shares
        or Fraction(panel["betula_percent_within_betula_ulmus"])
        != 100 * expected_shares[0] / (expected_shares[0] + expected_shares[2])
        or panel["scope"] != ancient_three_taxon.PANEL_SCOPE
    ):
        raise ValueError("Bokesjon labeled result or declared source terms differ")
    return raw


def _consume(
    repository: Path,
    build: Path,
    product: Path,
    product_sha256: str,
    *,
    expected_certificate: bytes | None = None,
) -> dict[str, Any]:
    repository = repository.resolve()
    build = build.absolute()
    if build.resolve() != build:
        raise ValueError("Bokesjon governed build cannot be redirected")
    before = _installation(repository, build)
    proposition = _statement(build)
    checker = build / CHECKER
    projection = panel_witness.reopen_panel(
        repository, product, product_sha256, checker=checker
    )
    labeled = _labeled_result(product, projection)
    request = encode({"source_panel": projection["witness"]})
    certificate = {
        "schema_version": "bokesjon-governed-source-panel.v1",
        "execution": "consumed",
        "scientific_acceptance": "not_evaluated",
        "governed_build": before,
        "theorem": THEOREM,
        "statement": proposition,
        "statement_sha256": STATEMENT_SHA256,
        "projection": projection,
        "declared_source_terms": sample_weighting.PUBLIC_SOURCE_TERMS,
        "labeled_result_sha256": sha256(labeled).hexdigest(),
        "checker_request_sha256": sha256(request).hexdigest(),
        "checker_output": "source-panel-accepted",
        "scope": SCOPE,
    }
    if expected_certificate is not None and encode(certificate) != expected_certificate:
        raise ValueError(
            "Bokesjon governed certificate differs from the reopened result"
        )
    verified = subprocess.run(
        [str(checker)],
        input=request,
        capture_output=True,
        check=False,
        timeout=30,
    )
    if verified.returncode != 0 or verified.stdout != b"source-panel-accepted\n":
        raise ValueError("Governed Bokesjon checker refused the composed input")
    if _installation(repository, build) != before:
        raise ValueError(
            "Bokesjon build, checker or source consumer changed during checking"
        )
    if panel_witness.reopen_panel(repository, product, product_sha256) != projection:
        raise ValueError("Bokesjon source panel changed during checking")
    if _labeled_result(product, projection) != labeled:
        raise ValueError("Bokesjon labeled result changed during checking")
    return certificate


def issue(
    repository: Path, build: Path, product: Path, product_sha256: str
) -> dict[str, Any]:
    """Consume the actual three-taxon product and bind its complete checked projection."""
    return _consume(repository, build, product, product_sha256)


def verify(
    repository: Path,
    build: Path,
    product: Path,
    product_sha256: str,
    raw: bytes,
    expected_receipt_sha256: str,
) -> None:
    """Require the retained consumer binding and repeat its witnessed readback."""
    if sha256(raw).hexdigest() != expected_receipt_sha256:
        raise ValueError("Bokesjon governed certificate identity differs")
    receipt = json.loads(raw)
    if (
        not isinstance(receipt, dict)
        or receipt.get("schema_version") != "bokesjon-governed-source-panel.v1"
        or receipt.get("theorem") != THEOREM
        or receipt.get("scope") != SCOPE
        or receipt.get("execution") != "consumed"
        or receipt.get("declared_source_terms") != sample_weighting.PUBLIC_SOURCE_TERMS
        or receipt.get("scientific_acceptance") != "not_evaluated"
    ):
        raise ValueError(
            "Bokesjon governed certificate lacks the reviewed consumer scope"
        )
    _consume(repository, build, product, product_sha256, expected_certificate=raw)
