"""Bind one two-taxon normalization witness to a reopened source product."""

from __future__ import annotations

import csv
from decimal import Decimal, InvalidOperation
from fractions import Fraction
import json
import math
from pathlib import Path
import subprocess
from typing import Any

from ..inputs.validation import validate_request


def _derive(
    directory: Path,
    manifest_sha256: str,
    manifest: dict[str, Any],
    request: dict[str, Any],
    input_root: Path,
) -> dict[str, Any]:
    """Revalidate source and compare binary64-input ratios with rounded output.

    The half-unit bound is a numerical comparison, not a proved rounding
    enclosure, and the supplied digest is only as authoritative as its source.
    """
    validate_request(request, input_root=input_root)
    if (
        request.get("schema_version") != "lra-point-reveals-request.v1"
        or request.get("operation") != "reveals"
        or request.get("data_kind") != "source_observations"
        or request["configuration"]["reveals"]["stochastic"] is not False
        or len(request["taxa"]) != 2
        or len(request["regional"]["samples"]) != 1
    ):
        raise ValueError("Two-taxon deterministic native REVEALS is required")
    taxa = request["taxa"]
    sample = request["regional"]["samples"][0]
    counts = sample["counts"]
    if len(counts) != 2 or any(
        type(value) is not int or value < 0 or int(float(value)) != value
        for value in counts
    ):
        raise ValueError("Exact two-taxon native counts are required")
    parameters = request["parameters"]
    if [row["taxon"] for row in parameters] != taxa:
        raise ValueError("Parameter taxon order differs")
    ppe = [float(row["ppe"]) for row in parameters]
    with (directory / "numerical/deposition_factors.csv").open(newline="") as stream:
        factors = list(csv.DictReader(stream))
    if [row["index"] for row in factors] != taxa:
        raise ValueError("Deposition taxon order differs")
    deposition = [float(row["K"]) for row in factors]
    if any(not math.isfinite(value) or value <= 0 for value in [*ppe, *deposition]):
        raise ValueError("Positive finite model factors are required")
    weights = [
        Fraction.from_float(float(count))
        / (Fraction.from_float(alpha) * Fraction.from_float(factor))
        for count, alpha, factor in zip(counts, ppe, deposition, strict=True)
    ]
    denominator = math.lcm(*(value.denominator for value in weights))
    numerators = [
        value.numerator * (denominator // value.denominator) for value in weights
    ]
    total = sum(numerators)
    if total <= 0:
        raise ValueError("Positive normalization denominator is required")
    with (directory / "numerical/reconstruction.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != 1:
        raise ValueError("One reconstruction row is required")
    rounded = [float(rows[0][f"{taxon}.mean"]) for taxon in taxa]
    for observed, numerator in zip(rounded, numerators, strict=True):
        exact = Fraction(100 * numerator, total)
        if not math.isfinite(observed) or abs(
            Fraction.from_float(observed) - exact
        ) > Fraction(1, 2000) + Fraction(1, 10**10):
            raise ValueError("Rounded product differs from exact normalization")
    raw_ref = next(
        row
        for row in request["evidence"]
        if row["evidence_id"] == sample["raw_evidence_id"]
    )
    return {
        "schema_version": "lra-two-taxon-normalization-witness.v1",
        "product_manifest_sha256": manifest_sha256,
        "request_sha256": manifest["request_sha256"],
        "raw_source_sha256": raw_ref["sha256"],
        "method_profile": request["method_profile"],
        "taxa": taxa,
        "native_source": sample["native_source"],
        "counts": counts,
        "ppe_binary64": [value.hex() for value in ppe],
        "deposition_binary64": [value.hex() for value in deposition],
        "rounded_mean_binary64": [value.hex() for value in rounded],
        "check": {
            "first": numerators[0],
            "second": numerators[1],
            "total": total,
            "scale": 1,
        },
    }


def prepare_two_taxon_witness(
    directory: Path,
    *,
    expected_manifest_sha256: str,
    input_root: Path,
) -> dict[str, Any]:
    """Create a source-bound witness without claiming the checker has run."""
    from .reading import read_lra_product

    verified = read_lra_product(
        directory, expected_manifest_sha256=expected_manifest_sha256
    )
    request = json.loads((directory / "request.json").read_bytes())
    result = _derive(
        directory, expected_manifest_sha256, verified.manifest(), request, input_root
    )
    read_lra_product(directory, expected_manifest_sha256=expected_manifest_sha256)
    return result


def _weighted_payload(witness: dict[str, Any]) -> dict[str, Any]:
    """Encode the admitted binary64 factors as exact positive rationals."""
    components = []
    for count, ppe, deposition in zip(
        witness["counts"],
        witness["ppe_binary64"],
        witness["deposition_binary64"],
        strict=True,
    ):
        ppe_value = Fraction.from_float(float.fromhex(ppe))
        dep_value = Fraction.from_float(float.fromhex(deposition))
        components.append(
            {
                "count": count,
                "ppe_num": ppe_value.numerator,
                "ppe_den": ppe_value.denominator,
                "dep_num": dep_value.numerator,
                "dep_den": dep_value.denominator,
            }
        )
    return {
        "first": witness["check"]["first"],
        "second": witness["check"]["second"],
        "total": witness["check"]["total"],
        "left": components[0],
        "right": components[1],
    }


def _decimal_bound_payload(raw: str, numerator: int, total: int) -> dict[str, int]:
    """Retain the exact finite decimal token from the product CSV."""
    if not isinstance(raw, str) or len(raw) > 128:
        raise ValueError("Invalid reported decimal")
    try:
        value = Decimal(raw)
    except InvalidOperation as error:
        raise ValueError("Invalid reported decimal") from error
    exponent = value.as_tuple().exponent
    if (
        not value.is_finite()
        or not isinstance(exponent, int)
        or not 0 <= value <= 100
        or abs(exponent) > 128
    ):
        raise ValueError("Reported decimal is outside the supported domain")
    exact = Fraction(value)
    return {
        "observed_num": exact.numerator,
        "observed_den": exact.denominator,
        "weight_num": numerator,
        "weight_total": total,
    }


def _unique_receipt_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Reject duplicate JSON keys instead of choosing one interpretation."""
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Decimal residual receipt contains duplicate keys")
        result[key] = value
    return result


def verify_two_taxon_witness(
    directory: Path,
    manifest_sha256: str,
    manifest: dict[str, Any],
    request: dict[str, Any],
    input_root: Path,
    certificate: dict[str, Any],
    checker: Path,
    weighted_checker: Path | None = None,
    decimal_checker: Path | None = None,
) -> None:
    """Compare every bound field, then invoke the caller-supplied shadow checker."""
    expected = _derive(directory, manifest_sha256, manifest, request, input_root)
    if json.dumps(certificate, sort_keys=True, allow_nan=False) != json.dumps(
        expected, sort_keys=True, allow_nan=False
    ):
        raise ValueError("Normalization witness differs from source product")
    completed = subprocess.run(
        [str(checker)],
        input=json.dumps(expected["check"]).encode(),
        capture_output=True,
        timeout=15,
        check=False,
    )
    if completed.returncode != 0 or completed.stdout != b"accepted\n":
        raise ValueError("Normalization checker did not accept the witness")
    if weighted_checker is not None:
        weighted = subprocess.run(
            [str(weighted_checker)],
            input=json.dumps(_weighted_payload(expected)).encode(),
            capture_output=True,
            timeout=15,
            check=False,
        )
        if weighted.returncode != 0 or weighted.stdout != b"weighted-accepted\n":
            raise ValueError(
                "Weighted normalization checker did not accept the witness"
            )
    if decimal_checker is not None:
        if weighted_checker is None:
            raise ValueError("Decimal residual checking requires the weighted checker")
        with (directory / "numerical/reconstruction.csv").open(newline="") as stream:
            rows = list(csv.DictReader(stream))
        if len(rows) != 1:
            raise ValueError("One reconstruction row is required")
        payloads = [
            _decimal_bound_payload(
                rows[0][f"{taxon}.mean"], numerator, expected["check"]["total"]
            )
            for taxon, numerator in zip(
                expected["taxa"],
                (expected["check"]["first"], expected["check"]["second"]),
                strict=True,
            )
        ]
        checked = subprocess.run(
            [str(decimal_checker)],
            input=json.dumps(payloads).encode(),
            capture_output=True,
            timeout=15,
            check=False,
        )
        try:
            receipt = json.loads(checked.stdout, object_pairs_hook=_unique_receipt_keys)
        except (UnicodeDecodeError, ValueError) as error:
            raise ValueError(
                "Decimal residual checker returned an invalid receipt"
            ) from error
        if (
            checked.returncode != 0
            or not isinstance(receipt, dict)
            or set(receipt) != {"kind", "verdicts"}
            or receipt["kind"] != "decimal-residual-verdicts"
            or not isinstance(receipt["verdicts"], list)
            or len(receipt["verdicts"]) != len(payloads)
            or any(value is not True for value in receipt["verdicts"])
        ):
            raise ValueError("Decimal residual checker refused the reported values")
    validate_request(request, input_root=input_root)
