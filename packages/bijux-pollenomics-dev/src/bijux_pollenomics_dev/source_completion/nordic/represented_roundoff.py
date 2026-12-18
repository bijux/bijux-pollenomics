"""Bound observed roundoff in captured baseline arithmetic with exact rationals."""

from dataclasses import dataclass
from fractions import Fraction
import json
import math
from math import lcm
from pathlib import Path
import subprocess
import sys
from typing import Any, Literal

from bijux_pollenomics.analysis.lra_validation.baselines import left_fold_binary64

from .represented_mixture import mixture_requests, validate_tolerance


@dataclass(frozen=True, slots=True)
class ObservedRoundoff:
    """Exact represented-output error and an operation-wise absolute bound."""

    actual_error: Fraction
    absolute_bound: Fraction
    signed_residual: Fraction = Fraction()
    division_error: Fraction = Fraction()
    operation_errors: tuple[Fraction, ...] = ()
    denominator_formation_error: Fraction | None = None
    denominator_effect: Fraction | None = None
    denominator_aware_bound: Fraction | None = None


RoundoffProfile = Literal["left-fold-binary64-v1", "runtime-python-sum-v1"]


def observed_roundoff(
    prediction: dict[str, Any], *, profile: RoundoffProfile = "left-fold-binary64-v1"
) -> dict[str, ObservedRoundoff]:
    """Bound one captured prediction using the replayed host operations.

    Product, addition and division errors are measured as exact differences
    between represented binary64 values and their rational operations. The
    captured output must match this replay. The runtime profile measures the
    aggregate reduction, not individual internal additions. The bound uses the
    supplied represented denominator. A declared profile additionally exposes
    denominator formation error and its contribution to a separate bound
    against the exact sum of the represented input weights. The Lean certificate
    covers the original represented-denominator decomposition only.
    Unversioned left-fold captures are conditional analyses of the supplied
    denominator and donor order; they do not establish the producer's trace.
    An unversioned runtime-profile replay additionally checks the denominator
    and ordering against the current interpreter, not the historical runtime.
    Runtime and source-capture provenance remain caller obligations.
    """
    if profile not in ("left-fold-binary64-v1", "runtime-python-sum-v1"):
        raise ValueError("Unsupported roundoff reduction profile")
    mixture_requests(prediction, Fraction())
    section = prediction["baseline_contributors"]
    donors = section["contributors"]
    declared = section.get("reduction_profile")
    if declared is not None and declared != profile:
        raise ValueError("Captured reduction profile differs from replay")
    if profile == "runtime-python-sum-v1" or declared is not None:
        ids = [donor["group_id"] for donor in donors]
        if ids != sorted(ids):
            raise ValueError("Runtime replay requires the producer's ordered donors")
    denominator = float(section["weight_sum"])
    if profile == "runtime-python-sum-v1" or declared is not None:
        weights = [float(donor["unnormalized_weight"]) for donor in donors]
        if prediction["method"] in {"training_mean", "nearest_site"} and any(
            weight != 1.0 for weight in weights
        ):
            raise ValueError("Runtime replay requires unit weights for this baseline")
        expected_denominator = (
            float(len(weights))
            if prediction["method"] in {"training_mean", "nearest_site"}
            else (
                sum(weights)
                if profile == "runtime-python-sum-v1"
                else left_fold_binary64(weights)
            )
        )
        if denominator != expected_denominator:
            raise ValueError(
                "Runtime replay denominator differs from the ordered weights"
            )
    exact_denominator = Fraction.from_float(denominator)
    exact_weight_sum = sum(
        (Fraction.from_float(float(donor["unnormalized_weight"])) for donor in donors),
        Fraction(),
    )
    result: dict[str, ObservedRoundoff] = {}
    for taxon in prediction["taxon_axis"]:
        total = 0.0
        exact_sum = Fraction()
        operation_errors: list[Fraction] = []
        products: list[float] = []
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
            products.append(product)
            if profile == "left-fold-binary64-v1":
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
        if profile == "runtime-python-sum-v1":
            total = sum(products)
            if not math.isfinite(total):
                raise ValueError("Roundoff replay accumulation is not finite")
            operation_errors.append(
                (
                    Fraction.from_float(total)
                    - sum(map(Fraction.from_float, products), Fraction())
                )
                / exact_denominator
            )
        represented = total / denominator
        if not math.isfinite(represented):
            raise ValueError("Roundoff replay output is not finite")
        captured = float(prediction["prediction_fractions"][taxon])
        if represented.hex() != captured.hex():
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
        denominator_formation_error = None
        denominator_effect = None
        denominator_aware_bound = None
        if declared is not None:
            if exact_weight_sum <= 0:
                raise ValueError("Exact represented weight sum must be positive")
            denominator_formation_error = exact_denominator - exact_weight_sum
            denominator_effect = (
                exact_sum / exact_denominator - exact_sum / exact_weight_sum
            )
            denominator_aware_bound = bound + abs(denominator_effect)
            if abs(residual + denominator_effect) > denominator_aware_bound:
                raise AssertionError("Denominator-aware roundoff bound differs")
        result[taxon] = ObservedRoundoff(
            abs(residual),
            bound,
            residual,
            division_error,
            tuple(operation_errors),
            denominator_formation_error,
            denominator_effect,
            denominator_aware_bound,
        )
    return result


def summarize_observed_roundoff(
    predictions: list[dict[str, Any]],
    tolerance: Fraction,
    *,
    checker: Path | None = None,
    profile: RoundoffProfile = "left-fold-binary64-v1",
) -> dict[str, object]:
    """Summarize exact observed bounds without claiming success for an empty roster."""
    validate_tolerance(tolerance)
    if profile not in ("left-fold-binary64-v1", "runtime-python-sum-v1"):
        raise ValueError("Unsupported roundoff reduction profile")
    count = 0
    maximum_error = Fraction()
    maximum_bound = Fraction()
    denominator_checks = 0
    unversioned_checks = 0
    maximum_denominator_error = Fraction()
    maximum_denominator_aware_bound = Fraction()
    pending: list[dict[str, object]] = []
    for row in predictions:
        for measurement in observed_roundoff(row, profile=profile).values():
            count += 1
            if row["baseline_contributors"].get("reduction_profile") is None:
                unversioned_checks += 1
            maximum_error = max(maximum_error, measurement.actual_error)
            maximum_bound = max(maximum_bound, measurement.absolute_bound)
            if measurement.denominator_aware_bound is not None:
                assert measurement.denominator_formation_error is not None
                denominator_checks += 1
                maximum_denominator_error = max(
                    maximum_denominator_error,
                    abs(measurement.denominator_formation_error),
                )
                maximum_denominator_aware_bound = max(
                    maximum_denominator_aware_bound, measurement.denominator_aware_bound
                )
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
        "unversioned_taxon_checks": unversioned_checks,
    }
    if denominator_checks:
        summary.update(
            denominator_aware_taxon_checks=denominator_checks,
            maximum_denominator_formation_error=str(maximum_denominator_error),
            maximum_denominator_aware_bound=str(maximum_denominator_aware_bound),
            denominator_aware_bound_within_tolerance=maximum_denominator_aware_bound
            <= tolerance,
        )
    if profile == "runtime-python-sum-v1":
        summary["reduction_profile"] = profile
        summary["replay_runtime"] = {
            "implementation": sys.implementation.name,
            "version": ".".join(str(part) for part in sys.version_info[:3]),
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
