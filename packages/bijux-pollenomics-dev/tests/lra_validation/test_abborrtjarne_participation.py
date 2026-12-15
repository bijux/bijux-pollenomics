"""Exercise participation on the pinned retained joint chronology input."""

from collections import Counter
from pathlib import Path

from bijux_pollenomics_dev.source_completion.pollen_age_support.depth_order.abborrtjarne_participation import (
    account,
)

ROOT = Path(__file__).resolve().parents[4]


def test_retained_participation_accounts_for_every_sample_bin() -> None:
    result = account(ROOT)
    rows = result["feasible"]
    assert {row["total_paths"] for row in rows} == {123480}
    assert Counter(row["disposition"] for row in rows) == {
        "necessary": 8,
        "optional": 49,
        "absent": 371,
    }
    assert len(result["paired_score_extrema"]) == 6
    for comparison in result["paired_score_extrema"]:
        for extremum in ("minimum", "maximum"):
            assert len(comparison[extremum]) == len(rows)
            assert all(
                0 <= row["paths_containing"] <= row["total_paths"]
                for row in comparison[extremum]
            )
