"""Check a common reference denominator against the fixed-site covariance consumer."""

from __future__ import annotations

from decimal import Decimal, localcontext
from fractions import Fraction
from typing import Any

import numpy as np

from bijux_pollenomics_lra.api import fixed_site_cover_covariance
from bijux_pollenomics_lra.reconstruction.fixed_site_covariance import (
    FixedSiteCovariance,
)

from .sources import CEREAL_PROXY, SOURCE_REFERENCE, TARGET_REFERENCE

COMPARISON_TOLERANCE = 2e-13
DIAGONAL_CONTROL_FLOOR = 1e-10


def cycle_error(direct: Fraction, first: Fraction, second: Fraction) -> Fraction:
    """Measure the exact difference between direct and indirect positive ratios."""
    if min(direct, first, second) <= 0:
        raise ValueError("Reference cycle ratios must be positive")
    return abs(direct - first * second)


def _decimal_covariance(
    ppe: list[Decimal], sd: list[Decimal], reference: int
) -> list[list[Decimal]]:
    """Calculate an independent ratio-covariance oracle for the declared diagonal input."""
    denominator = ppe[reference]
    shared_variance = sd[reference] ** 2 / denominator**4
    return [
        [
            Decimal(0)
            if reference in (i, j)
            else ((sd[i] / denominator) ** 2 if i == j else Decimal(0))
            + left * right * shared_variance
            for j, right in enumerate(ppe)
        ]
        for i, left in enumerate(ppe)
    ]


def _decimal_expected(
    counts: list[int], deposition: list[Decimal], ppe: list[Decimal], sd: list[Decimal]
) -> tuple[list[Decimal], list[list[Decimal]]]:
    """Check original PPE effects directly, without calling the reconstruction engine."""
    corrected = [
        Decimal(n) / (k * p) for n, k, p in zip(counts, deposition, ppe, strict=True)
    ]
    total = sum(corrected)
    cover = [value / total for value in corrected]
    derivatives = [
        [
            value * (other - Decimal(i == j)) * sd[j] / ppe[j]
            for j, other in enumerate(cover)
        ]
        for i, value in enumerate(cover)
    ]
    return cover, [
        [
            sum((a * b for a, b in zip(left, right, strict=True)), Decimal(0))
            for right in derivatives
        ]
        for left in derivatives
    ]


def _difference(left: Any, right: Any) -> float:
    a, b = np.asarray(left, dtype=float), np.asarray(right, dtype=float)
    if a.shape != b.shape or not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ValueError("Covariance comparison axes or finiteness differ")
    return float(np.max(np.abs(a - b)))


def _reconstruct(
    counts: list[int],
    factors: list[Decimal],
    values: np.ndarray,
    covariance: np.ndarray,
) -> FixedSiteCovariance:
    # The original producer supplies a complete mathematical panel under its
    # declared sparse-zero hypothesis. Source presence remains a separate peer.
    return fixed_site_cover_covariance(
        np.asarray([counts]),
        np.asarray([factors], dtype=float),
        values,
        covariance,
        taxon_measured=np.ones((1, len(counts)), dtype=bool),
    )


def _compare_window(
    window: dict[str, Any],
    response: list[dict[str, Any]],
    ppe: list[Decimal],
    sd: list[Decimal],
    ratio: np.ndarray,
    covariance: np.ndarray,
    cereal: int,
) -> dict[str, Any]:
    fields = (
        ("cover", "conditional_cover"),
        ("ppe_covariance", "assumed_ppe_covariance"),
        ("counting_covariance", "counting_covariance"),
        ("total_covariance", "total_conditional_covariance"),
        ("standard_error", "conditional_standard_error"),
    )
    counts = window["hypothesized_panel_counts"][0]
    saved_responses = window["numerical_profiles"]
    if (
        len(window["hypothesized_panel_counts"]) != 1
        or len(saved_responses) != len(response) + 1
        or saved_responses[-1]["transport_profile"]
        != "metadata_radius_wind_3_zero_ppe_uncertainty"
        or window["source_measurement_complete_claimed"] is not False
        or sum(counts) != window["panel_NISP_sum"]
        or sum(counts) + window["unparameterized_reported_NISP_sum"]
        != window["reported_all_pollen_NISP_sum"]
    ):
        raise ValueError("Bussjösjön window or declared count support differs")
    results = []
    original_ppe = np.asarray(ppe, dtype=float)
    original_covariance = np.diag(np.asarray(sd, dtype=float) ** 2)
    diagonal = np.diag(np.diag(covariance))
    for transport, saved in zip(response, saved_responses[:-1], strict=True):
        if (
            transport["profile"] != saved["transport_profile"]
            or len(transport["factors"]) != 1
        ):
            raise ValueError("Bussjösjön response scope or profile identity differs")
        factors = transport["factors"][0]
        original = _reconstruct(counts, factors, original_ppe, original_covariance)
        reexpressed = _reconstruct(counts, factors, ratio, covariance)
        diagonalized = _reconstruct(counts, factors, ratio, diagonal)
        expected_cover, expected_ppe = _decimal_expected(counts, factors, ppe, sd)
        invariance = {
            field: _difference(getattr(original, field), getattr(reexpressed, field))
            for field, _ in fields
        }
        retained = {
            field: _difference(getattr(original, field), saved[key])
            for field, key in fields
            if key in saved
        }
        independent = {
            "cover": _difference(reexpressed.cover, expected_cover),
            "ppe_covariance": _difference(reexpressed.ppe_covariance, expected_ppe),
        }
        if (
            max(*invariance.values(), *retained.values(), *independent.values())
            > COMPARISON_TOLERANCE
        ):
            raise ValueError(
                "Bussjösjön reference re-expression or archive correspondence differs"
            )
        dependence_loss = _difference(
            reexpressed.ppe_covariance, diagonalized.ppe_covariance
        )
        if dependence_loss <= DIAGONAL_CONTROL_FLOOR:
            raise ValueError(
                "Bussjösjön diagonal control no longer distinguishes shared dependence"
            )
        results.append(
            {
                "transport_profile": transport["profile"],
                "matched_original_vs_reexpressed_max_abs": invariance,
                "matched_original_vs_retained_max_abs": retained,
                "matched_reexpressed_vs_decimal_max_abs": independent,
                "diagonal_only_ppe_covariance_max_abs_error": dependence_loss,
                "cerealia_proxy_cover_fraction": float(reexpressed.cover[cereal]),
                "cerealia_proxy_ppe_only_sd_fraction": float(
                    np.sqrt(reexpressed.ppe_covariance[cereal, cereal])
                ),
                "cerealia_proxy_diagonal_only_ppe_sd_fraction": float(
                    np.sqrt(diagonalized.ppe_covariance[cereal, cereal])
                ),
            }
        )
    return {
        "younger_cal_bp": float(window["younger_cal_bp"]),
        "older_cal_bp_exclusive": float(window["older_cal_bp_exclusive"]),
        "native_sample_count": window["native_sample_count"],
        "all_reported_NISP_sum": window["reported_all_pollen_NISP_sum"],
        "retained_panel_NISP_sum": window["panel_NISP_sum"],
        "unparameterized_reported_NISP_sum": window[
            "unparameterized_reported_NISP_sum"
        ],
        "actual_source_target_presence_counts": window[
            "actual_source_target_presence_counts"
        ],
        "actual_explicit_zero_rows": window["actual_explicit_zero_rows"],
        "assumed_zero_parameter_cells": window["assumed_zero_parameter_cells"],
        "assumed_zero_source_cells": window["assumed_zero_source_cells"],
        "source_support_sha256": window["source_support_sha256"],
        "source_support_key": window["source_support_key"],
        "responses": results,
    }


def compare_bussjosjon(case: dict[str, Any]) -> dict[str, Any]:
    """Compare a declared change of reference without introducing a different profile."""
    with localcontext() as context:
        context.prec = 60
        axis = case["parameter_taxa"]
        reference, cereal, source = (
            axis.index(name)
            for name in (TARGET_REFERENCE, CEREAL_PROXY, SOURCE_REFERENCE)
        )
        ppe = list(map(Decimal, case["parameter_ppe"]))
        sd = list(map(Decimal, case["parameter_sd"]))
        values = np.asarray(ppe, dtype=float)
        deviation = np.asarray(sd, dtype=float)
        denominator = values[reference]
        jacobian = np.eye(len(axis)) / denominator
        jacobian[:, reference] -= values / denominator**2
        jacobian[reference, :] = 0
        propagated = (jacobian * deviation**2) @ jacobian.T
        propagated = (propagated + propagated.T) / 2
        if (
            _difference(propagated, _decimal_covariance(ppe, sd, reference))
            > COMPARISON_TOLERANCE
        ):
            raise ValueError(
                "Bussjösjön shared reference covariance differs from the ratio oracle"
            )
        windows = [
            _compare_window(
                window,
                case["response"],
                ppe,
                sd,
                values / denominator,
                propagated,
                cereal,
            )
            for window in case["results"]
        ]
        ratios = [Fraction(value) / Fraction(ppe[reference]) for value in ppe]
        direct = Fraction(ppe[cereal]) / Fraction(ppe[source])
        first = Fraction(ppe[reference]) / Fraction(ppe[source])
        cycle_residual = cycle_error(direct, first, ratios[cereal])
        if cycle_residual:
            raise ValueError("Same-profile Bussjösjön reference cycle differs")
        return {
            "source_reference": SOURCE_REFERENCE,
            "target_reference": TARGET_REFERENCE,
            "ratio_units": "dimensionless PPE relative to the named reference",
            "taxon_axis": axis,
            "source_ppe": [str(value) for value in ppe],
            "source_sd": [str(value) for value in sd],
            "target_ppe_ratios": [str(value) for value in ratios],
            "conditional_target_ppe_covariance": propagated.tolist(),
            "source_ppe_covariance": "Retained diagonal model in Poaceae units. The transformed Betula row is zero and uncertain shared denominators remain in off-diagonal entries.",
            "same_profile_cycle": {
                "source": SOURCE_REFERENCE,
                "via": TARGET_REFERENCE,
                "target": CEREAL_PROXY,
                "direct": str(direct),
                "first": str(first),
                "second": str(ratios[cereal]),
                "absolute_error": str(cycle_residual),
                "absolute_tolerance": "0",
                "scope": "Algebraic correspondence inside one retained source edition, with no independent cross-study edge.",
            },
            "case": case["scenario"],
            "native_dataset_id": case["native_dataset_id"],
            "chronology_id": case["chronology_id"],
            "native_sample_population": case["native_samples"],
            "included_native_samples": case["included_native_samples"],
            "windows": windows,
            "absolute_binary64_tolerance": COMPARISON_TOLERANCE,
            "diagonal_only_control_floor": DIAGONAL_CONTROL_FLOOR,
            "regional_open_land_and_cereal_effect": {
                "status": "unavailable",
                "reason": "Bussjösjön uses fixed geometry and a retained large-grass cereal proxy, with no eligible regional open-land or cereal requests admitted.",
            },
        }
