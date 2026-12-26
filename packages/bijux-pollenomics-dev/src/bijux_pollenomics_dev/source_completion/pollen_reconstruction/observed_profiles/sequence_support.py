"""Describe reported historical-lookup runs without filling missing horizons."""

from __future__ import annotations

from collections import defaultdict
from fractions import Fraction
from typing import Any

from .historical_policy import DIRECT_LABELS
from .profiles import sample_support


def _emit_run(
    rows: list[dict[str, Any]], run: list[dict[str, Any]], profile: dict[str, Any]
) -> None:
    if not run:
        return
    rows.append(
        {
            **profile,
            "run_status": "consecutive_reported_native_samples"
            if len(run) > 1
            else "isolated_reported_native_sample",
            "positive_sample_ids": [row["sample_id"] for row in run],
            "positive_observation_ids": [
                identity for row in run for identity in row["positive_observation_ids"]
            ],
            "start_depth_cm": run[0]["depth"],
            "end_depth_cm": run[-1]["depth"],
            "run_definition": "adjacent_reported_positive_cells_under_historical_unreviewed_lookup;unknown_or_explicit_zero_breaks_run",
        }
    )
    run.clear()


def sequence_support(
    counts: dict[str, Any],
    occurrences: list[dict[str, Any]],
    windows: list[dict[str, Any]],
) -> dict[str, Any]:
    """Bound recorded detection fractions, never continuous cultivation duration.

    The sample denominator is the declared native roster, not a pollen sum.
    Lower/upper rates are logical completions of unknown recorded cells; they
    are neither estimated occurrence probabilities nor confidence intervals.
    """
    by_dataset: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_sample: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in occurrences:
        if row["historical_lookup"] in DIRECT_LABELS:
            by_sample[row["sample_id"]].append(row)
    for sample in counts["samples"]:
        support = sample_support(sample)
        values = by_sample[sample["sample_id"]]
        positive = [
            row
            for row in values
            if row["historical_count"] is not None and row["historical_count"] > 0
        ]
        zero = [row for row in values if row["historical_count"] == 0]
        status = (
            "reported_positive"
            if positive
            else "reported_zero_in_present_channel"
            if zero and all(row["historical_count"] is not None for row in values)
            else "unknown_source_cell"
        )
        by_dataset[sample["dataset_id"]].append(
            {
                **sample,
                **support,
                "historical_status": status,
                "positive_observation_ids": [row["observation_id"] for row in positive],
            }
        )
    rows = []
    profiles = []
    for dataset, samples in sorted(by_dataset.items()):
        ordered = sorted(
            samples,
            key=lambda row: (
                row["source_sample_ordinal"] is None,
                row["source_sample_ordinal"] or 0,
                row["sample_id"],
            ),
        )
        usable = all(
            row["depth"] is not None and row["source_sample_ordinal"] is not None
            for row in ordered
        )
        increasing = usable and all(
            a["depth"] <= b["depth"] for a, b in zip(ordered, ordered[1:], strict=False)
        )
        positive_count = sum(
            row["historical_status"] == "reported_positive" for row in ordered
        )
        unknown_count = sum(
            row["historical_status"] != "reported_positive" for row in ordered
        )
        profile = {
            "dataset_id": dataset,
            "site_id": ordered[0]["site_id"],
            "sample_count": len(ordered),
            "source_order_status": "increasing_native_depth"
            if increasing
            else "requires_source_depth_order_reconciliation",
            "reported_positive_samples": positive_count,
            "unknown_samples": unknown_count,
            "sample_detection_fraction_lower": str(
                Fraction(positive_count, len(ordered))
            ),
            "sample_detection_fraction_upper": str(
                Fraction(positive_count + unknown_count, len(ordered))
            ),
            "completion_convention": "unknown_source_cells_may_be_zero_or_positive;not_a_presence_probability",
            "duration_lower_bp": None,
            "duration_upper_bp": None,
            "duration_status": "unavailable_without_qualified_sampling_reporting_and_chronology_convention",
            "farming_onset_status": "not_inferred_from_first_observed_grain",
        }
        profiles.append(profile)
        if not increasing:
            rows.append(
                {
                    **profile,
                    "run_status": "unavailable_depth_order_reconciliation",
                    "positive_sample_ids": [],
                    "start_depth_cm": None,
                    "end_depth_cm": None,
                }
            )
            continue
        run: list[dict[str, Any]] = []

        for row in ordered:
            if row["historical_status"] == "reported_positive":
                run.append(row)
            else:
                _emit_run(rows, run, profile)
        _emit_run(rows, run, profile)
        profile["longest_reported_run_samples"] = max(
            (
                len(row["positive_sample_ids"])
                for row in rows
                if row["dataset_id"] == dataset
            ),
            default=0,
        )
        if not any(row["dataset_id"] == dataset for row in rows):
            rows.append(
                {
                    **profile,
                    "run_status": "no_reported_positive_native_sample",
                    "positive_sample_ids": [],
                    "start_depth_cm": None,
                    "end_depth_cm": None,
                }
            )
    by_model: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for window in windows:
        by_model[(window["dataset_id"], window["chronology_id"])].append(window)
    window_rates = []
    for (dataset, model), cells in sorted(by_model.items()):
        if len(cells) != 25 or {row["window"] for row in cells} != set(range(25)):
            raise ValueError("The historical window support frame is incomplete")
        positive_windows = sum(bool(row["positive_sample_ids"]) for row in cells)
        # A zero in one reported taxon cannot close the remaining unreported
        # historical lookup channels in the absence of a reporting convention.
        unknown = sum(not row["positive_sample_ids"] for row in cells)
        window_rates.append(
            {
                "dataset_id": dataset,
                "chronology_id": model,
                "declared_windows": 25,
                "reported_positive_windows": positive_windows,
                "unknown_windows": unknown,
                "window_detection_fraction_lower": str(Fraction(positive_windows, 25)),
                "window_detection_fraction_upper": str(
                    Fraction(positive_windows + unknown, 25)
                ),
                "scope": "source_point_window_completion_not_continuous_presence_or_equal_sampling_effort",
            }
        )
    return {
        "runs": rows,
        "sample_profiles": profiles,
        "window_profiles": window_rates,
        "sample_cells": [row for roster in by_dataset.values() for row in roster],
        "scope": "historical_unreviewed_recorded_detection_support_no_cereal_class_or_cultivation_admission",
    }
