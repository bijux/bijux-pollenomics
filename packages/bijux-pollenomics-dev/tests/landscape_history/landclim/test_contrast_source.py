"""Source-bound grid, support and sample-identity contrast controls."""

import csv
from pathlib import Path

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.contrast_source import (
    _grid_rows,
    source_contrasts,
)
from bijux_pollenomics_dev.landscape_history.landclim.inputs import WINDOWS


def test_mixed_grid_history_is_refused() -> None:
    rows = [
        {"grid_id": "a", "younger_bp": start, "older_bp": end} for start, end in WINDOWS
    ]
    rows[3]["grid_id"] = "b"
    with pytest.raises(ValueError, match="different source owner"):
        _grid_rows("a", rows)


def test_retained_source_contrasts_preserve_ownership_and_support() -> None:
    root = Path(__file__).resolve().parents[5]
    result = source_contrasts(root)
    assert len(result["transitions"]) == 26 * 24 * 2
    summaries = result["support_summaries"]
    assert len(summaries) == 24 * 2 * 2
    for summary in summaries:
        assert (
            summary["eligible_count"] + summary["unavailable_count"]
            == summary["requested_count"]
        )
        assert (
            summary["increase_count"] + summary["decrease_count"] + summary["tie_count"]
            == summary["eligible_count"]
        )
    latest_fixed = next(
        r
        for r in summaries
        if r["younger_start_bp"] == 0
        and r["metric"] == "source_OL"
        and r["support"] == "fixed_recent"
    )
    latest_available = next(
        r
        for r in summaries
        if r["younger_start_bp"] == 0
        and r["metric"] == "source_OL"
        and r["support"] == "available_pair"
    )
    assert (
        latest_fixed["eligible_count"] == 21
        and latest_available["eligible_count"] == 24
    )
    missing = next(
        row
        for row in result["transitions"]
        if row["grid_id"] == "932"
        and row["metric"] == "source_OL"
        and row["younger_start_bp"] == 0
    )
    assert missing["change_pp"] is None and missing["direction"] == "unavailable"
    comparisons = result["common_support_comparisons"]
    assert len(comparisons) == 4
    assert all(row["grid_ids"] == comparisons[0]["grid_ids"] for row in comparisons)
    old = next(row for row in comparisons if row["comparison"] == "preindustrial")
    assert (
        old["younger_start_bp"],
        old["younger_end_bp"],
        old["older_start_bp"],
        old["older_end_bp"],
    ) == (350, 700, 700, 1200)
    assert result["terminal_calendar"]["status"] == "unavailable"
    assert result["raw_0_100"]["status"] == "not_equated"
    assert result["bounded_point_screen"]["roster"]["neotoma:54001:552391:38422"] == 10
    with (
        root / "reports/science/swedish-landscape-history/paired-source-cells.csv"
    ).open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    by_key = {(row["grid_id"], row["window_bp1950"]): row for row in rows}
    latest = next(
        row
        for row in result["transitions"]
        if row["grid_id"] == "829"
        and row["metric"] == "source_OL"
        and row["younger_start_bp"] == 0
    )
    independently = float(by_key["829", "0-100 BP"]["OL"]) - float(
        by_key["829", "100-350 BP"]["OL"]
    )
    assert latest["change_pp"] == pytest.approx(independently, abs=1e-12)
