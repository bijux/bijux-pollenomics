"""Bound observed roundoff in captured baseline arithmetic with exact rationals."""

from dataclasses import dataclass
from fractions import Fraction
import json
import math
from math import lcm
from pathlib import Path
import subprocess
from typing import Any

from .represented_mixture import mixture_requests, validate_tolerance


@dataclass(frozen=True, slots=True)
class ObservedRoundoff:
    """Exact represented-output error and an operation-wise absolute bound."""

    actual_error: Fraction
    absolute_bound: Fraction
    signed_residual: Fraction = Fraction()
    division_error: Fraction = Fraction()
    operation_errors: tuple[Fraction, ...] = ()


def observed_roundoff(prediction: dict[str, Any]) -> dict[str, ObservedRoundoff]:
    """Bound one captured prediction using the replayed host operations.

    Product, addition and division errors are measured as exact differences
    between represented binary64 values and their rational operations. The
    captured output must match this replay. The bound is data- and runtime-
    specific; it is not an a priori IEEE error theorem or a source certificate.
    """
    mixture_requests(prediction, Fraction())
    section = prediction["baseline_contributors"]
    donors = section["contributors"]
    denominator = float(section["weight_sum"])
    exact_denominator = Fraction.from_float(denominator)
    result: dict[str, ObservedRoundoff] = {}
    for taxon in prediction["taxon_axis"]:
        total = 0.0
        exact_sum = Fraction()
        operation_errors: list[Fraction] = []
        for donor in donors:
            value = float(donor["closed_composition"][taxon])
            weight = float(donor["unnormalized_weight"])
            exact_product = Fraction.from_float(value) * Fraction.from_float(weight)
            product = value * weight
            if not math.isfinite(product):
                raise ValueError("Roundoff replay product is not finite")
            operation_errors.append(
                (Fraction.from_float(product) - exact_product) / exact_denominator
            )
            updated = total + product
            if not math.isfinite(updated):
                raise ValueError("Roundoff replay accumulation is not finite")
            operation_errors.append(
                (
                    Fraction.from_float(updated)
                    - Fraction.from_float(total)
                    - Fraction.from_float(product)
                )
                / exact_denominator
            )
            total = updated
            exact_sum += exact_product
        represented = total / denominator
        if not math.isfinite(represented):
            raise ValueError("Roundoff replay output is not finite")
        if represented != prediction["prediction_fractions"][taxon]:
            raise ValueError("Captured prediction differs from roundoff replay")
        division_error = (
            Fraction.from_float(represented)
            - Fraction.from_float(total) / exact_denominator
        )
        residual = Fraction.from_float(represented) - exact_sum / exact_denominator
        bound = sum((abs(error) for error in operation_errors), Fraction()) + abs(
            division_error
        )
        if (
            residual != division_error + sum(operation_errors, Fraction())
            or abs(residual) > bound
        ):
            raise AssertionError("Observed roundoff decomposition differs")
        result[taxon] = ObservedRoundoff(
            abs(residual), bound, residual, division_error, tuple(operation_errors)
        )
    return result


def summarize_observed_roundoff(
    predictions: list[dict[str, Any]],
    tolerance: Fraction,
    *,
    checker: Path | None = None,
) -> dict[str, object]:
    """Summarize exact observed bounds without claiming success for an empty roster."""
    validate_tolerance(tolerance)
    count = 0
    maximum_error = Fraction()
    maximum_bound = Fraction()
    pending: list[dict[str, object]] = []
    for row in predictions:
        for measurement in observed_roundoff(row).values():
            count += 1
            maximum_error = max(maximum_error, measurement.actual_error)
            maximum_bound = max(maximum_bound, measurement.absolute_bound)
            if checker is not None:
                pending.append(roundoff_certificate(measurement, tolerance))
        if checker is not None and len(pending) >= 256:
            check_roundoff_certificates(pending, checker)
            pending.clear()
    if checker is not None and pending:
        check_roundoff_certificates(pending, checker)
    summary: dict[str, object] = {
        "taxon_checks": count,
        "maximum_error": str(maximum_error),
        "maximum_bound": str(maximum_bound),
        "bound_within_tolerance": maximum_bound <= tolerance if count else None,
    }
    if checker is not None:
        summary["error_decomposition_certified"] = bool(count)
    return summary


def roundoff_certificate(
    measurement: ObservedRoundoff, tolerance: Fraction
) -> dict[str, object]:
    """Encode host-supplied error terms as common-scale exact integers."""
    validate_tolerance(tolerance)
    if measurement.actual_error != abs(
        measurement.signed_residual
    ) or measurement.absolute_bound != abs(measurement.division_error) + sum(
        (abs(value) for value in measurement.operation_errors), Fraction()
    ):
        raise ValueError("Roundoff measurement does not match its error terms")
    terms = (
        measurement.signed_residual,
        measurement.division_error,
        *measurement.operation_errors,
    )
    scale = lcm(*(term.denominator for term in terms))

    def encode(value: Fraction) -> int:
        return value.numerator * (scale // value.denominator)

    return {
        "residual": encode(measurement.signed_residual),
        "division": encode(measurement.division_error),
        "errors": [encode(value) for value in measurement.operation_errors],
        "scale": scale,
        "toleranceNum": tolerance.numerator,
        "toleranceDen": tolerance.denominator,
    }


def check_roundoff_certificates(
    certificates: list[dict[str, object]], checker: Path
) -> None:
    """Require a selected checker to accept a bounded nonempty certificate batch."""
    if not 0 < len(certificates) <= 512:
        raise ValueError("Roundoff certificate batch must be nonempty and bounded")
    payload = json.dumps(certificates, separators=(",", ":")).encode()
    if len(payload) > 16 * 1024 * 1024:
        raise ValueError("Roundoff certificate batch is too large")
    response = subprocess.run(
        [str(checker)], input=payload, capture_output=True, check=False, timeout=120
    )
    if (response.returncode, response.stdout) != (0, b"accepted\n"):
        raise ValueError("Observed roundoff checker refused the supplied terms")
