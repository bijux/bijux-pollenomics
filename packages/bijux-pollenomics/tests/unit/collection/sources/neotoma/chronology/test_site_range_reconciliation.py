"""Neotoma site labels retain same-unit child evidence and unknowns."""

from copy import deepcopy

import pytest

from bijux_pollenomics.collection.sources.neotoma.chronology.site_spans import (
    format_neotoma_age_range,
    reconcile_site_age_ranges,
)


def test_same_unit_zero_and_negative_values_do_not_cross_age_systems() -> None:
    stored = [
        {"units": "Radiocarbon years BP", "ageyoung": None, "ageold": 9660},
        {"units": "Calibrated radiocarbon years BP", "ageyoung": -26, "ageold": 11004},
        {"units": "Calendar years BP", "ageyoung": None, "ageold": 80},
    ]
    datasets = [
        {
            "agerange": [
                {"units": "Radiocarbon years BP", "ageyoung": 0, "ageold": 9660},
                {
                    "units": "Calibrated radiocarbon years BP",
                    "ageyoung": 0,
                    "ageold": 9000,
                },
            ],
            "samples": [
                {
                    "ages": [
                        {
                            "units": "Calibrated radiocarbon years BP",
                            "ageyoung": -26,
                            "ageold": 11004,
                        }
                    ]
                }
            ],
        }
    ]
    before = deepcopy((stored, datasets))
    ranges, notes = reconcile_site_age_ranges(stored, datasets)
    assert [format_neotoma_age_range(row) for row in ranges] == [
        "0 to 9660",
        "-26 to 11004",
        "80",
    ]
    assert len(notes) == 2
    assert (
        notes[0][0] == "Radiocarbon years BP" and "site summary differs" in notes[0][1]
    )
    assert notes[1][0] == "Calendar years BP" and "unavailable" in notes[1][1]
    assert (stored, datasets) == before


def test_incomplete_child_endpoints_are_not_filled_by_stored_summary() -> None:
    stored = [{"units": "Calendar years BP", "ageyoung": 40, "ageold": 100}]
    datasets = [
        {"agerange": [{"units": "Calendar years BP", "ageyoung": None, "ageold": 100}]}
    ]
    ranges, notes = reconcile_site_age_ranges(stored, datasets)
    assert ranges[0]["ageyoung"] is None
    assert format_neotoma_age_range(ranges[0]) == "100"
    assert "40 to 100" in notes[0][1]
    assert "endpoint is unavailable" in notes[0][1]


def test_missing_or_unrecognized_child_endpoint_never_invents_zero() -> None:
    stored = [{"units": "Calendar years BP", "ageyoung": None, "ageold": 200}]
    datasets = [
        {"agerange": [{"units": "Calendar years BP", "ageyoung": None, "ageold": None}]}
    ]
    ranges, notes = reconcile_site_age_ranges(stored, datasets)
    assert ranges == stored
    assert "unavailable" in notes[0][1]


def test_child_only_ranges_remain_context_and_find_actual_zero() -> None:
    ranges, notes = reconcile_site_age_ranges(
        None,
        [{"agerange": [{"units": "Calendar years BP", "ageyoung": 0, "ageold": 20}]}],
    )
    assert ranges[0]["ageyoung"] == 0
    assert notes == []


def test_duplicate_stored_unit_is_not_misrepresented_as_summary_only() -> None:
    stored = [
        {"units": "Calendar years BP", "ageyoung": 0, "ageold": 20},
        {"units": "Calendar years BP", "ageyoung": 10, "ageold": 30},
    ]
    with pytest.raises(ValueError, match="Duplicate.*units"):
        reconcile_site_age_ranges(stored, [])


def test_child_only_partial_range_marks_missing_endpoint() -> None:
    ranges, notes = reconcile_site_age_ranges(
        None,
        [
            {
                "agerange": [
                    {"units": "Calendar years BP", "ageyoung": None, "ageold": 20}
                ]
            }
        ],
    )
    assert ranges[0]["ageyoung"] is None
    assert notes == [("Calendar years BP", "A retained child endpoint is unavailable.")]
