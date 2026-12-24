"""Verify a pinned regional comparison and its retained host product."""

from __future__ import annotations

from copy import deepcopy
import csv
from fractions import Fraction
import hashlib
import json
from math import isfinite
from pathlib import Path
import re
from typing import Any

from bijux_pollenomics.analysis.lra.inputs.lock_custody import (
    validate_historical_request,
)
from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product
from bijux_pollenomics.core.filesystem import read_regular_file

from .reference import exact_cover, log_weight_conditioning, ratio_sensitivity_bounds
from .workflow import (
    HISTORICAL_LOCK,
    PRODUCT,
    PRODUCT_SHA256,
    REQUEST,
    REQUEST_SHA256,
    _disqover_assessment,
)


def _without_lock_digest(request: dict[str, Any]) -> dict[str, Any]:
    result = deepcopy(request)
    locks = [row for row in result["evidence"] if row["role"] == "dependency_lock"]
    if len(locks) != 1:
        raise ValueError("one dependency lock is required")
    locks[0]["sha256"] = "omitted"
    return result


def _verify_case(case: dict[str, Any]) -> None:
    if (
        case.get("absolute_tolerance_pp") != "1/10000000000"
        or case.get("positive_support_relative_tolerance") != "1/10000000000"
        or case.get("relative_weight_box") != "1/100"
    ):
        raise ValueError("saved comparison tolerances differ")
    taxa, counts, ppe, factors = (
        case[key] for key in ("taxa", "counts", "ppe", "deposition")
    )
    if (
        not taxa
        or any(not isinstance(name, str) or not name for name in taxa)
        or len(set(taxa)) != len(taxa)
    ):
        raise ValueError("unique taxon axis required")
    expected = exact_cover(counts, ppe, factors)
    if len(taxa) != len(expected) or case["exact_percent_rational"] != [
        str(value) for value in expected
    ]:
        raise ValueError("saved exact regional reference differs")
    observed = case["current_percent"]
    if len(observed) != len(expected) or any(
        not isinstance(value, (float, int))
        or isinstance(value, bool)
        or not isfinite(value)
        for value in observed
    ):
        raise ValueError("saved current output is invalid")
    differences = [
        Fraction.from_float(float(value)) - exact
        for value, exact in zip(observed, expected, strict=True)
    ]
    if case["signed_error_rational"] != [str(value) for value in differences]:
        raise ValueError("saved current/reference differences differ")
    if any(
        (value == 0 and error != 0)
        or abs(error) > Fraction(1, 10**10)
        or (value > 0 and abs(error) > value / 10**10)
        for value, error in zip(expected, differences, strict=True)
    ):
        raise ValueError("saved comparison exceeds its tolerance")
    bounds = ratio_sensitivity_bounds(expected, Fraction(1, 100))
    if case["marginal_box_percent"] != [
        [str(low), str(high)] for low, high in bounds
    ] or case["log_weight_jacobian_row_sum_fraction"] != [
        str(value) for value in log_weight_conditioning(expected)
    ]:
        raise ValueError("saved deterministic sensitivity differs")


def verify_retained(
    repository: Path, directory: Path, *, expected_report_sha256: str
) -> dict[str, Any]:
    """Check report bytes, source custody, product identity and exact arithmetic."""
    repository = repository.resolve()
    directory = directory.resolve()
    if not directory.is_relative_to(repository):
        raise ValueError("retained comparison must be in the repository")
    report_bytes = read_regular_file(
        directory / "comparison.json", max_bytes=8 * 1024 * 1024
    )
    if hashlib.sha256(report_bytes).hexdigest() != expected_report_sha256:
        raise ValueError("comparison differs from the expected digest")
    report: dict[str, Any] = json.loads(report_bytes)
    if (
        report["schema"] != "swedish-regional-exact-comparison.v1"
        or report["source_request_sha256"] != REQUEST_SHA256
        or report["retained_product_manifest_sha256"] != PRODUCT_SHA256
    ):
        raise ValueError("retained comparison source identity differs")
    owner_hashes = report.get("comparison_owner_sha256")
    if (
        not isinstance(owner_hashes, dict)
        or set(owner_hashes) != {"workflow.py", "reference.py"}
        or any(
            not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None
            for value in owner_hashes.values()
        )
    ):
        raise ValueError("retained comparison owner identities are invalid")
    original_bytes = read_regular_file(repository / REQUEST, max_bytes=8 * 1024 * 1024)
    if hashlib.sha256(original_bytes).hexdigest() != REQUEST_SHA256:
        raise ValueError("source request identity differs")
    original = json.loads(original_bytes)
    original_lock = next(
        row["sha256"]
        for row in original["evidence"]
        if row["role"] == "dependency_lock"
    )
    if (
        report["historical_lock_sha256"] != original_lock
        or report["method_configuration"] != original["configuration"]
        or report["basin"] != original["regional"]["basin"]
        or report["disqover_assessment"] != _disqover_assessment(repository)
    ):
        raise ValueError("retained scientific context differs")
    validate_historical_request(
        original, input_root=repository, archived_lock=HISTORICAL_LOCK
    )
    read_lra_product(repository / PRODUCT, expected_manifest_sha256=PRODUCT_SHA256)
    saved = read_lra_product(
        directory / "host-product",
        expected_manifest_sha256=report["current_product_manifest_sha256"],
    )
    request = json.loads((saved.product.directory / "request.json").read_bytes())
    if (
        not isinstance(report.get("current_lock_sha256"), str)
        or re.fullmatch(r"[0-9a-f]{64}", report["current_lock_sha256"]) is None
    ):
        raise ValueError("invalid retained lock identity")
    archive = (
        Path("data/provenance/dependency-locks")
        / report["current_lock_sha256"]
        / "uv.lock"
    )
    current_lock = next(
        row["sha256"] for row in request["evidence"] if row["role"] == "dependency_lock"
    )
    if current_lock != report["current_lock_sha256"]:
        raise ValueError("retained execution lock differs")
    if report["current_lock_archive"] != archive.as_posix() or _without_lock_digest(
        request
    ) != _without_lock_digest(original):
        raise ValueError("retained request or lock archive differs")
    validate_historical_request(request, input_root=repository, archived_lock=archive)
    case = report["case"]
    _verify_case(case)
    if (
        case["taxa"] != original["taxa"]
        or case["counts"] != original["regional"]["samples"][0]["counts"]
        or case["ppe"] != [row["ppe"] for row in original["parameters"]]
    ):
        raise ValueError("retained comparison axis or source inputs differ")
    with (saved.product.directory / "numerical/deposition_factors.csv").open(
        newline="", encoding="utf-8"
    ) as stream:
        factors = list(csv.DictReader(stream))
    if [row["index"] for row in factors] != case["taxa"] or [
        float(row["K"]) for row in factors
    ] != case["deposition"]:
        raise ValueError("retained deposition factors differ")
    with (saved.product.directory / "numerical/reconstruction.csv").open(
        newline="", encoding="utf-8"
    ) as stream:
        reconstruction = list(csv.DictReader(stream))
    if (
        len(reconstruction) != 1
        or [float(reconstruction[0][f"{taxon}.mean"]) for taxon in case["taxa"]]
        != report["reported_percent"]
    ):
        raise ValueError("retained host estimates differ")
    if report.get("reported_rounding_comparison_tolerance_pp") != 0.000501 or any(
        abs(a - b) > 0.000501
        for a, b in zip(
            report["reported_percent"], case["current_percent"], strict=True
        )
    ):
        raise ValueError("retained host rounded estimates differ")
    for label in (
        "taxon_permutation",
        "one_count_increase",
        "zero_count",
        "extreme_positive_response",
        "extreme_common_scale",
    ):
        _verify_case(report["controls"][label])
    permutation = report["controls"]["taxon_permutation"]
    for field in ("taxa", "counts", "ppe", "deposition", "exact_percent_rational"):
        if permutation[field] != list(reversed(case[field])):
            raise ValueError("retained taxon permutation differs")
    perturbation = report["controls"]["one_count_increase"]
    perturbed_counts = case["counts"].copy()
    perturbed_counts[0] += 1
    if (
        any(
            perturbation[field] != case[field]
            for field in ("taxa", "ppe", "deposition")
        )
        or perturbation["counts"] != perturbed_counts
        or perturbation["exact_percent_rational"] == case["exact_percent_rational"]
    ):
        raise ValueError("retained count perturbation differs")
    expected_synthetic = {
        "zero_count": ([0, 1], [1.0, 1.0], [1.0, 1.0]),
        "extreme_positive_response": ([1, 1], [1e308, 1.0], [1.0, 1.0]),
        "extreme_common_scale": ([2, 1], [1e308, 1e308], [2.0, 1.0]),
    }
    for label, (counts, ppe, deposition) in expected_synthetic.items():
        control = report["controls"][label]
        if (
            control["taxa"],
            control["counts"],
            control["ppe"],
            control["deposition"],
        ) != (["a", "b"], counts, ppe, deposition):
            raise ValueError("retained synthetic control differs")
    refusals = {
        "zero_support": ([0, 0], [1.0, 1.0], [1.0, 1.0]),
        "missing_factor": ([1, 1], [1.0, 1.0], [1.0]),
    }
    for label, (counts, ppe, deposition) in refusals.items():
        control = report["controls"][label]
        if (
            (control["taxa"], control["counts"], control["ppe"], control["deposition"])
            != (["a", "b"], counts, ppe, deposition)
            or control.get("status") != "refused"
            or control.get("reference_status") != "refused"
            or not isinstance(control.get("reason"), str)
            or not control["reason"]
            or not isinstance(control.get("reference_reason"), str)
            or not control["reference_reason"]
        ):
            raise ValueError("retained refusal controls are incomplete")
    return report
