"""Keep cross-edition singleton candidates descriptive until source admission."""

from __future__ import annotations

import csv
import io
import math
from typing import Any

from bijux_pollenomics.collection.sources.landclim.time_windows.marquer_candidate import (
    _SINGLETONS,
)
from bijux_pollenomics.reporting.modeled_context.metric_families import EXACT_TAXA

# Candidate labels are source descriptions, not an admitted taxon crosswalk.
# The first edition's PFT members are reported in Trondman et al. (2015),
# Table 1; second-edition labels use the retained PANGAEA parameter table and
# the source-native archive headers.
SINGLETON_CANDIDATES = (
    ("TBE1", "Picea", "Picea", "Picea abies"),
    ("TBE2", "Abies", "Abies.alba", "Abies alba"),
    ("IBE", "Pinus", "Pinus", "Pinus sylvestris"),
    ("TSE", "Juniperus", "Juniperus", "Juniperus communis"),
    ("TSD", "Salix", "Salix", "Salix"),
    ("LSE", "Calluna vulgaris", "Calluna.vulgaris", "Calluna vulgaris"),
)


def validate_source_definitions(content: bytes) -> None:
    """Check the second-edition membership and source-native output labels."""
    if (
        tuple((first, code) for code, first, _, _ in SINGLETON_CANDIDATES)
        != _SINGLETONS
    ):
        raise ValueError("First-edition singleton candidate definitions changed")
    rows = list(csv.DictReader(io.StringIO(content.decode("utf-8-sig"))))
    groups: dict[str, list[str]] = {}
    current = ""
    for row in rows:
        current = row["PFT"] or current
        groups.setdefault(current, []).append(
            row["Plant taxa/Pollen-morphological types"]
        )
    labels = dict(EXACT_TAXA)
    for code, _, native, source in SINGLETON_CANDIDATES:
        if groups.get(code) != [source] or labels.get(native) != source:
            raise ValueError("Second-edition singleton candidate definitions changed")


def _finite_or_none(value: object) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("Candidate source value must be numeric or missing")
    number = float(value)
    return number if math.isfinite(number) else None


def candidate_rows(
    rows: list[dict[str, Any]],
    first: dict[tuple[str, str], dict[str, Any]],
    second: dict[tuple[str, str], dict[str, Any]],
) -> list[dict[str, Any]]:
    """Retain source values separately without claiming a common denominator."""
    output = []
    for row in rows:
        key = (row["physical_cell"], row["window"])
        a, b = first.get(key), second.get(key)
        if (a is None) != (row["landclim_i"] is None) or (b is None) != (
            row["landclim_ii"] is None
        ):
            raise ValueError("Candidate source population differs from edition join")
        for pft, first_name, second_key, second_name in SINGLETON_CANDIDATES:
            left = (
                None
                if a is None
                else {
                    "pft": pft,
                    "paper_taxon_label": first_name,
                    "mean": _finite_or_none(a["mean"][pft]),
                    "standard_error": _finite_or_none(a["se"][pft]),
                    "unit": "proportion_of_grid_cell",
                    "row_status": row["landclim_i"]["status"],
                }
            )
            right = (
                None
                if b is None
                else {
                    "pft": pft,
                    "archive_taxon_key": second_key,
                    "parameter_taxon_label": second_name,
                    "taxon_mean": _finite_or_none(b["mean"][second_key]),
                    "taxon_standard_error": _finite_or_none(b["se"][second_key]),
                    "pft_mean": _finite_or_none(b["mean"][pft]),
                    "pft_standard_error": _finite_or_none(b["se"][pft]),
                    "unit": "percentage_cover",
                    "row_status": row["landclim_ii"]["status"],
                    "row_reason": row["landclim_ii"].get("reason"),
                }
            )
            comparison = None
            if right is not None and right["row_status"] == "eligible":
                if any(
                    right[name] is None
                    for name in (
                        "taxon_mean",
                        "taxon_standard_error",
                        "pft_mean",
                        "pft_standard_error",
                    )
                ):
                    raise ValueError("Eligible singleton source value is missing")
                comparison = {
                    "mean_equal": right["taxon_mean"] == right["pft_mean"],
                    "standard_error_equal": right["taxon_standard_error"]
                    == right["pft_standard_error"],
                }
            output.append(
                {
                    "physical_cell": key[0],
                    "window": key[1],
                    "candidate_pft": pft,
                    "landclim_i": left,
                    "landclim_ii": right,
                    "landclim_ii_within_edition_arithmetic": comparison,
                    "cross_edition_difference_pp": None,
                    "cross_edition_status": "not_admitted",
                    "reason": "Taxon concepts and cell/window-specific denominator correspondence are not source-qualified across editions.",
                }
            )
    return output
