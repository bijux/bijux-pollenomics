"""Preserve release-specific evergreen grouping and conditional source alternatives."""

from __future__ import annotations

from fractions import Fraction
import math
from typing import Any

REPORT_SHA256 = "980d6a8a9e231189888e8f906debb2c40f3c0596b06879583ebb29f4a4454fee"
CERTIFICATE_SHA256 = "aa52a02c6523a576f2f7b7014c76a011c75b79ccab1b8627d09436e50986746d"
GROUP_REPORT = "reports/science/publication-correspondence/pft-crosswalk/group-identification/report.json"
GROUP_CERTIFICATE = "reports/science/publication-correspondence/pft-crosswalk/group-identification/certificates.json"
ARCHIVE = "data/landclim/raw/landclim_ii_reveals_results.zip"


def evergreen_members(report: dict[str, Any], archive_digest: str) -> tuple[str, ...]:
    """Admit the represented 2021 grouping only for its recorded source edition."""
    if (
        report.get("dataset_doi") != "10.1594/PANGAEA.937075"
        or report.get("source_path") != ARCHIVE
        or report.get("source_sha256") != archive_digest
        or report.get("grouping_equal_across_windows") is not True
        or report.get("historical_transform_authenticated") is not False
        or report.get("certificate_product", {}).get("sha256") != CERTIFICATE_SHA256
    ):
        raise ValueError("LandClim II grouping source or certificate differs")
    groups = [g for g in report["output_groups"] if g.get("name") == "ET"]
    if len(groups) != 1 or not isinstance(groups[0].get("taxa"), list):
        raise ValueError("Evergreen grouping is ambiguous")
    members = tuple(groups[0]["taxa"])
    if (
        not all(isinstance(x, str) and x for x in members)
        or len(set(members)) != len(members)
        or members.count("Juniperus") != 1
    ):
        raise ValueError("Evergreen grouping members differ")
    return members


def _number(value: object) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("Group value must be numeric or missing")
    result = float(value)
    return result if math.isfinite(result) else None


def grouped_rows(
    rows: list[dict[str, Any]],
    first: dict[tuple[str, str], dict[str, Any]],
    second: dict[tuple[str, str], dict[str, Any]],
    members: tuple[str, ...],
) -> list[dict[str, Any]]:
    """Keep first-edition source labels and the second-edition group distinct."""
    output = []
    for row in rows:
        key = (row["physical_cell"], row["window"])
        a, b = first.get(key), second.get(key)
        if (a is None) != (row["landclim_i"] is None) or (b is None) != (
            row["landclim_ii"] is None
        ):
            raise ValueError("Grouped source population differs from edition join")
        left = (
            None
            if a is None
            else {
                "release": "PANGAEA.897303",
                "native_group": "Evergreen Trees",
                "mean": _number(a["evergreen"]),
                "native_tse_mean": _number(a["tse"]),
                "standard_error": _number(a["evergreen_se"]),
                "native_tse_standard_error": _number(a["tse_se"]),
                "unit": "proportion_of_grid_cell",
                "status": row["landclim_i"]["status"],
                "reason": row["landclim_i"].get("reason"),
                "membership": "Historical group-to-TSE inclusion is not authenticated here.",
            }
        )
        if left is not None:
            if any(
                left[field] is not None and not 0 <= left[field] <= 1
                for field in ("mean", "native_tse_mean")
            ):
                raise ValueError(
                    "LandClim I group mean lies outside proportion support"
                )
            if any(
                left[field] is not None and left[field] < 0
                for field in ("standard_error", "native_tse_standard_error")
            ):
                raise ValueError("LandClim I group standard error is negative")
            left["mean_availability"] = (
                "available" if left["mean"] is not None else "missing_or_nonfinite"
            )
            left["tse_availability"] = (
                "available"
                if left["native_tse_mean"] is not None
                else "missing_or_nonfinite"
            )
        right = None
        if b is not None:
            values = {name: _number(b["mean"].get(name)) for name in members}
            errors = {name: _number(b["se"].get(name)) for name in members}
            native = _number(b["mean"].get("ET"))
            native_error = _number(b["se"].get("ET"))
            eligible = row["landclim_ii"]["status"] == "eligible"
            missing_values = sorted(
                name for name, value in values.items() if value is None
            )
            missing_errors = sorted(
                name for name, error in errors.items() if error is None
            )
            without = None
            component_sum = None
            source_residual = None
            mean_ready = eligible and native is not None and not missing_values
            if eligible and (
                native_error is not None
                and native_error < 0
                or any(error is not None and error < 0 for error in errors.values())
            ):
                raise ValueError("LandClim II group standard error is invalid")
            if mean_ready:
                assert native is not None and values["Juniperus"] is not None
                subtotal = sum(
                    Fraction.from_float(value)
                    for value in values.values()
                    if value is not None
                )
                if not 0 <= native <= 100 or any(
                    value is not None and not 0 <= value <= 100
                    for value in values.values()
                ):
                    raise ValueError(
                        "Evergreen grouping lies outside percentage support"
                    )
                if abs(subtotal - Fraction.from_float(native)) > Fraction(1, 10**9):
                    raise ValueError(
                        "Evergreen grouping differs from represented source"
                    )
                component_sum = float(subtotal)
                source_residual = float(Fraction.from_float(native) - subtotal)
                without = float(subtotal - Fraction.from_float(values["Juniperus"]))
            right = {
                "release": "PANGAEA.937075",
                "native_group": "ET",
                "mean": native,
                "standard_error": native_error,
                "represented_components": values,
                "represented_component_standard_errors": errors,
                "without_juniperus_standard_error": None,
                "uncertainty_scope": "Marginal standard errors do not identify the covariance needed for the alternative group.",
                "missing_constituents": missing_values,
                "missing_standard_error_constituents": missing_errors,
                "group_mean_status": "available" if mean_ready else "unavailable",
                "group_standard_error_status": "available"
                if eligible and native_error is not None and not missing_errors
                else "unavailable",
                "component_sum_mean": component_sum,
                "native_minus_component_sum": source_residual,
                "without_juniperus_mean": without,
                "alternative_definition": "Sum the represented non-Juniperus components; this is a conditional grouping, not a historical source label.",
                "unit": "percentage_cover",
                "status": row["landclim_ii"]["status"],
                "reason": row["landclim_ii"].get("reason"),
                "quality": row["landclim_ii"].get("quality"),
                "membership": "Unique represented binary grouping under the recorded tolerance; historical group intent is not authenticated.",
            }
        output.append(
            {
                "physical_cell": key[0],
                "window": key[1],
                "landclim_i": left,
                "landclim_ii": right,
                "cross_edition_difference_pp": None,
                "cross_edition_status": "not_admitted",
                "reason": "Shared category definitions, contributors and cell/window denominators require source-qualified review.",
            }
        )
    return output


def _fraction(value: object) -> Fraction:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
    ):
        raise ValueError("Calibration value must be finite numeric")
    return Fraction(value)


def monotone_calibration(
    rows: list[dict[str, Any]], complete_cells: list[str], window: str
) -> dict[str, Any]:
    """Return a sharp finite L-infinity monotone fit on a declared matched cohort."""
    if len(set(complete_cells)) != len(complete_cells):
        raise ValueError("Calibration cohort repeats a cell")
    selected = [
        row
        for row in rows
        if row["window"] == window and row["physical_cell"] in complete_cells
    ]
    if (
        len(selected) != len(complete_cells)
        or {row["physical_cell"] for row in selected} != set(complete_cells)
        or any(row["status"] != "paired" for row in selected)
    ):
        raise ValueError("Calibration cohort is not paired in the requested window")
    if not selected:
        return {"status": "unavailable_empty_cohort", "window": window, "count": 0}
    points = sorted(
        (
            _fraction(r["landclim_i"]["mean"]) * 100,
            _fraction(r["landclim_ii"]["mean"]),
            r["physical_cell"],
        )
        for r in selected
    )
    excess = max(
        (y - z for x, y, _ in points for u, z, _ in points if x <= u),
        default=Fraction(0),
    )
    epsilon = max(Fraction(0), excess) / 2
    witness = []
    running: Fraction | None = None
    for x in sorted({p[0] for p in points}):
        ys = [p[1] for p in points if p[0] == x]
        next_value = max(ys) - epsilon
        running = next_value if running is None else max(running, next_value)
        if any(abs(running - y) > epsilon for y in ys):
            raise ValueError("Monotone witness does not attain the bound")
        witness.append(
            {
                "input_pp": str(x),
                "fitted_pp": str(running),
                "cells": [p[2] for p in points if p[0] == x],
            }
        )
    return {
        "status": "computed",
        "window": window,
        "count": len(selected),
        "maximum_error_pp_exact": str(epsilon),
        "maximum_error_pp": float(epsilon),
        "witness": witness,
        "scope": "Descriptive native labels on the declared common cohort; not taxon harmonization, scientific validation or a fitted historical conversion.",
    }
