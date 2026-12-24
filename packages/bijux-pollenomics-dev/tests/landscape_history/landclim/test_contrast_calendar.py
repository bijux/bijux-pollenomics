"""Controls for window means, gaps and finite endpoint membership."""

from copy import deepcopy

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.contrast_calendar import (
    adjacent_changes,
    membership_boundaries,
    recent_turning,
)


def _rows(values: list[float | None]) -> list[dict[str, object]]:
    return [
        {
            "younger_bp": 100 * i,
            "older_bp": 100 * (i + 1),
            "status": "eligible" if value is not None else "no_data",
            "source_OL": value,
        }
        for i, value in enumerate(values)
    ]


def test_staggered_and_synchronous_mean_reversals_share_endpoint_sign() -> None:
    synchronous = adjacent_changes(_rows([1, 2, 3, 4, 3, 2, 1, 0]), "source_OL")
    staggered = adjacent_changes(_rows([1, 2, 3, 2, 1, 0, 0, 0]), "source_OL")
    first, second = recent_turning(synchronous), recent_turning(staggered)
    assert first["latest_direction"] == second["latest_direction"] == "decrease"
    assert first["timing_status"] == second["timing_status"] == "mean_sign_reversal"
    assert first["contrast_span_older_bp"] != second["contrast_span_older_bp"]


def test_gap_tie_and_oldest_boundary_remain_distinct() -> None:
    gap = recent_turning(
        adjacent_changes(_rows([1, 2, None, 4, 5, 6, 7, 8]), "source_OL")
    )
    assert gap["timing_status"] == "intervening_gap_or_tie"
    assert gap["earlier_unavailable"] == 2
    tie = recent_turning(adjacent_changes(_rows([1, 2, 2, 4, 5, 6, 7, 8]), "source_OL"))
    assert tie["timing_status"] == "intervening_gap_or_tie" and tie["earlier_tied"] == 1
    censored = recent_turning(
        adjacent_changes(_rows([1, 2, 3, 4, 5, 6, 7, 8]), "source_OL")
    )
    assert censored["timing_status"] == "older_boundary_censored"
    assert censored["earlier_same_direction"] == 6


def test_unavailable_means_do_not_become_zero_or_annual_rates() -> None:
    changes = adjacent_changes(_rows([None, 2, 3]), "source_OL")
    assert changes[0]["change_pp"] is None and changes[0]["direction"] == "unavailable"
    assert changes[1]["change_pp"] == -1 and changes[1]["rate_pp_per_year"] is None
    bad = deepcopy(_rows([1, 2]))
    bad[0]["status"] = "invalid"
    with pytest.raises(ValueError, match="Unavailable source"):
        adjacent_changes(bad, "source_OL")


def test_integer_endpoint_membership_processes_ties_and_gap() -> None:
    ages = {"site:a": 10, "site:b": 10, "site:c": 59}
    events = membership_boundaries(ages, 100)
    for event in events:
        boundary = event["lower_bp"]
        assert event["before"] == sorted(
            k for k, age in ages.items() if boundary - 1 <= age < boundary + 99
        )
        assert event["at"] == sorted(
            k for k, age in ages.items() if boundary <= age < boundary + 100
        )
    tied = next(event for event in events if event["lower_bp"] == 11)
    assert tied["before"] == ["site:a", "site:b", "site:c"] and tied["at"] == ["site:c"]
    assert not any(event["lower_bp"] == 25 for event in events)
