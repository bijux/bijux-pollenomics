"""Recheck a reopened native three-taxon REVEALS product with a trusted checker."""

from collections.abc import Mapping
import csv
from fractions import Fraction
from hashlib import sha256
import io
import json
import math
from pathlib import Path
import subprocess
from typing import Any

from ....core.filesystem import read_regular_file
from ..inputs.validation import validate_request
from .normalization import _decimal_bound_payload


def _member_rows(
    directory: Path,
    name: str,
    hashes: Mapping[str, str] | None,
) -> list[dict[str, str]]:
    member = directory / name
    if hashes is None:
        with member.open(newline="") as stream:
            return list(csv.DictReader(stream))
    captured = read_regular_file(member, max_bytes=max(1, member.lstat().st_size))
    if sha256(captured).hexdigest() != hashes.get(name):
        raise ValueError("Verified three-taxon product member differs: " + name)
    with io.StringIO(captured.decode("utf-8"), newline="") as stream:
        return list(csv.DictReader(stream))


def derive_three_taxon_witness(
    directory: Path,
    request: dict[str, Any],
    source_root: Path,
    *,
    expected_member_hashes: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Derive exact weights and compare reported axes from the captured CSV members."""
    validate_request(request, input_root=source_root)
    if (
        request.get("schema_version") != "lra-point-reveals-request.v1"
        or request.get("operation") != "reveals"
        or request.get("data_kind") != "source_observations"
        or request["configuration"]["reveals"]["stochastic"] is not False
        or len(request["taxa"]) != 3
        or len(request["regional"]["samples"]) != 1
    ):
        raise ValueError("Three-taxon deterministic native REVEALS is required")
    taxa = request["taxa"]
    counts = request["regional"]["samples"][0]["counts"]
    if len(counts) != 3 or any(
        type(value) is not int or value < 0 or int(float(value)) != value
        for value in counts
    ):
        raise ValueError("Exact three-taxon native counts are required")
    parameters = request["parameters"]
    if [row["taxon"] for row in parameters] != taxa:
        raise ValueError("Parameter taxon order differs")
    ppe = [float(row["ppe"]) for row in parameters]
    factors = _member_rows(
        directory, "numerical/deposition_factors.csv", expected_member_hashes
    )
    if [row["index"] for row in factors] != taxa:
        raise ValueError("Deposition taxon order differs")
    deposition = [float(row["K"]) for row in factors]
    if any(not math.isfinite(value) or value <= 0 for value in [*ppe, *deposition]):
        raise ValueError("Positive finite model factors are required")
    components = []
    weights = []
    for count, ppe_value, dep_value in zip(counts, ppe, deposition, strict=True):
        p, d = Fraction.from_float(ppe_value), Fraction.from_float(dep_value)
        components.append(
            {
                "count": count,
                "ppe_num": p.numerator,
                "ppe_den": p.denominator,
                "dep_num": d.numerator,
                "dep_den": d.denominator,
            }
        )
        weights.append(Fraction(count) / (p * d))
    scale = math.lcm(*(weight.denominator for weight in weights))
    numerators = [
        weight.numerator * (scale // weight.denominator) for weight in weights
    ]
    total = sum(numerators)
    if counts[0] <= 0 or total <= 0:
        raise ValueError("Three-taxon checker requires a positive first count")
    rows = _member_rows(
        directory, "numerical/reconstruction.csv", expected_member_hashes
    )
    if len(rows) != 1:
        raise ValueError("One reconstruction row is required")
    raw_values = [rows[0][f"{taxon}.mean"] for taxon in taxa]
    for raw, numerator in zip(raw_values, numerators, strict=True):
        token = _decimal_bound_payload(raw, numerator, total)
        observed = Fraction(token["observed_num"], token["observed_den"])
        if abs(observed - Fraction(100 * numerator, total)) > Fraction(
            1, 2000
        ) + Fraction(1, 10**10):
            raise ValueError("Reported decimal differs from exact normalization")
    payload: dict[str, Any] = {
        "first": numerators[0],
        "second": numerators[1],
        "third": numerators[2],
        "total": total,
        "left": components[0],
        "middle": components[1],
        "right": components[2],
    }
    for index, numerator in enumerate(numerators):
        share = Fraction(100 * numerator, total)
        payload[f"share_{index}"] = {"num": share.numerator, "den": share.denominator}
    return {"checker_request": payload, "reported_decimals": raw_values}


def verify_three_taxon_product(
    directory: Path, request: dict[str, Any], source_root: Path, checker: Path
) -> None:
    """Check a reopened product and repeat source and output checks after the call."""
    before = derive_three_taxon_witness(directory, request, source_root)
    result = subprocess.run(
        [str(checker)],
        input=json.dumps(before["checker_request"]).encode(),
        capture_output=True,
        timeout=15,
        check=False,
    )
    if result.returncode != 0 or result.stdout != b"three-taxon-accepted\n":
        raise ValueError("Three-taxon normalization checker did not accept the product")
    if derive_three_taxon_witness(directory, request, source_root) != before:
        raise ValueError("Three-taxon source or product changed during checking")
