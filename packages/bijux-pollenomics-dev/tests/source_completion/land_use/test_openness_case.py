"""Reconcile conditional allocation witnesses with the published source."""

from fractions import Fraction
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.land_use import (
    openness_case,
    openness_partition,
)


def test_actual_grid_preserves_both_opposite_use_trends() -> None:
    root = Path(__file__).resolve().parents[5]
    result = openness_case.build(root)
    rows = result["scenarios"]
    assert len(rows) == 6
    by_scenario: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        by_scenario.setdefault(row["scenario"], []).append(row)
        observed = Fraction(row["open_fraction"])
        used = Fraction(row["used_fraction"])
        within_used = Fraction(row["open_in_used"])
        outside = Fraction(row["open_in_unused"])
        cereal = Fraction(row["cereal_assumed_used"])
        assert within_used + outside == observed
        assert cereal <= within_used <= used
        assert outside <= 1 - used
        assert Fraction(row["non_cereal_open_fraction"]) == observed - cereal
    increasing = by_scenario["increasing_use"]
    decreasing = by_scenario["decreasing_use"]
    constant = by_scenario["constant_use"]
    assert Fraction(increasing[0]["used_fraction"]) < Fraction(
        increasing[1]["used_fraction"]
    )
    assert Fraction(decreasing[0]["used_fraction"]) > Fraction(
        decreasing[1]["used_fraction"]
    )
    assert constant[0]["used_fraction"] == constant[1]["used_fraction"]
    assert increasing[0]["open_fraction"] == decreasing[0]["open_fraction"]
    assert increasing[1]["open_fraction"] == decreasing[1]["open_fraction"]
    assert set(result["support_refusals"]) == {
        "KK10",
        "HYDE",
        "archaeology",
        "cereal_pollen",
        "pasture",
    }


def test_changed_source_pin_refuses(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = Path(__file__).resolve().parents[5]
    monkeypatch.setitem(openness_case.INPUT_PINS, openness_case.PAIRED, "0" * 64)
    with pytest.raises(ValueError, match="source identities differ"):
        openness_case.build(root)


def test_foreign_calculation_owner_refuses(monkeypatch: pytest.MonkeyPatch) -> None:
    root = Path(__file__).resolve().parents[5]
    monkeypatch.setattr(
        openness_partition, "__file__", str(root / "artifacts/foreign-partition.py")
    )
    with pytest.raises(ValueError, match="owner differs"):
        openness_case.build(root)


def test_case_reports_unidentified_ecology_and_exact_controls() -> None:
    root = Path(__file__).resolve().parents[5]
    account = openness_case.build(root)
    assert account["control_results"]["equal_openness"] == "3/5"
    assert account["control_results"]["overlap_union_bounds"] == ["3/5", "1"]
    assert account["control_results"]["zero_cereal_crop_bounds"] == ["0", "1"]
    assert (
        "not an evidence-based plausible interval"
        in account["openness_evidence"]["used_land"]
    )
    assert "independent dated" in account["support_refusals"]["archaeology"]
