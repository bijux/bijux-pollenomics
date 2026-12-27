"""Check the retained nine-label Figure 6 error comparison and conditional bounds."""

from __future__ import annotations

from collections.abc import Sequence
from fractions import Fraction
from math import isfinite
from typing import Any

LABELS = frozenset(
    {
        ("Skåne", "Picea"),
        ("Skåne", "Pinus"),
        ("Skåne", "Betula"),
        ("Skåne", "Poaceae"),
        ("Skåne", "Cerealia-t"),
        ("Småland", "Picea"),
        ("Småland", "Pinus"),
        ("Småland", "Betula"),
        ("Småland", "Poaceae"),
    }
)


def check(rows: Sequence[dict[str, str]], report: dict[str, Any]) -> dict[str, Any]:
    """Reconcile retained rows; half-point bounds are a declared hypothetical model."""
    expected_source = {
        "source_url": "https://cp.copernicus.org/articles/6/483/2010/",
        "source_pdf_sha256": "46bd92497d03169735b9a4665d71214c5dd8ff52ceddf39c577f0a4495fe73bd",
        "source_figure": 6,
        "source_page": 490,
        "data_status": "manually_transcribed_rounded_published_figure_labels",
        "selection": "taxon_named_in_all_three_panels_within_region",
        "repository_prediction_validated": False,
        "full_26_taxon_accuracy_estimated": False,
    }
    if any(report.get(key) != value for key, value in expected_source.items()):
        raise ValueError("Source or scope identity differs")
    labels = [(row["region"], row["taxon"]) for row in rows]
    if len(labels) != len(LABELS) or frozenset(labels) != LABELS:
        raise ValueError("Figure label population differs")
    errors: dict[str, list[int]] = {"pollen": [], "reveals": []}
    for row in rows:

        def integer(key: str, current: dict[str, str] = row) -> int:
            text = current[key]
            if not text.isascii() or not text.isdigit() or str(int(text)) != text:
                raise ValueError("Figure percentages must be whole percentage points")
            value = int(text)
            if value > 100:
                raise ValueError("Figure percentage outside 0–100")
            return value

        observed = integer("observed_vegetation_percent")
        for method in errors:
            error = abs(integer(f"{method}_percent") - observed)
            if integer(f"{method}_absolute_error_pp") != error:
                raise ValueError("Stored absolute error differs")
            errors[method].append(error)
    n = len(rows)
    if report.get("matched_named_taxa") != n:
        raise ValueError("Report denominator differs")
    means = {method: Fraction(sum(values), n) for method, values in errors.items()}
    for method, value in means.items():
        saved = report[f"pooled_named_subset_{method}_mae_pp"]
        if (
            isinstance(saved, bool)
            or not isinstance(saved, (int, float))
            or not isfinite(saved)
            or abs(float(value) - saved) > 1e-12
        ):
            raise ValueError("Report mean differs")
    subsets = report.get("regional_subsets")
    if not isinstance(subsets, list) or len(subsets) != 2:
        raise ValueError("Regional populations differ")
    if {subset["region"] for subset in subsets} != {"Skåne", "Småland"}:
        raise ValueError("Regional identities differ")
    for subset in subsets:
        indices = [
            index for index, row in enumerate(rows) if row["region"] == subset["region"]
        ]
        if subset["matched_named_taxa"] != len(indices):
            raise ValueError("Regional denominator differs")
        for method, values in errors.items():
            mean = Fraction(sum(values[index] for index in indices), len(indices))
            saved = subset[f"{method}_mean_absolute_error_pp"]
            if (
                isinstance(saved, bool)
                or not isinstance(saved, (int, float))
                or not isfinite(saved)
                or abs(float(mean) - saved) > 1e-12
            ):
                raise ValueError("Regional mean differs")
    # Each displayed value is assumed within half a percentage point, so
    # triangle inequality gives a conservative one-point error deviation.
    bounds = {
        method: (max(Fraction(), value - 1), value + 1)
        for method, value in means.items()
    }
    return {
        "means": means,
        "bounds": bounds,
        "ordering_separated": bounds["reveals"][1] < bounds["pollen"][0],
    }
