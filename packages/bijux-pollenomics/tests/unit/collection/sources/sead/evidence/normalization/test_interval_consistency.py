"""Projected chronology cannot contradict its native date bounds."""

from __future__ import annotations

import pytest

from bijux_pollenomics.collection.sources.sead.evidence.normalization import (
    SeadChronologyClaim,
    normalize_sead_chronology_claims,
)


def _claim(kind: str, fields: dict[str, object]) -> SeadChronologyClaim:
    row_key, id_key = (
        ("dating_range_rows", "analysis_dating_range_id")
        if kind == "dating"
        else ("dendro_date_rows", "dendro_date_id")
    )
    rows = [
        {
            "site_id": 6468,
            "site_uuid": "fixture",
            row_key: [{id_key: 34, "analysis_entity_id": 30, **fields}],
        }
    ]
    return normalize_sead_chronology_claims(
        rows, provenance_record_id="fixture", build_id="fixture", bounded=True
    )[0]


@pytest.mark.parametrize(
    "kind,native",
    [
        ("dating", {"low_value": 1000, "high_value": 1200}),
        ("dendro", {"age_younger": 1000, "age_older": 1200}),
    ],
)
def test_contradictory_native_and_canonical_intervals_are_refused(
    kind: str, native: dict[str, object]
) -> None:
    claim = _claim(
        kind,
        {"age_type": "cal BP", **native, "time_start_bp": 3000, "time_end_bp": 3200},
    )
    assert claim["chronology_eligibility"] == "refused"
    assert claim["younger_bp"] is None and claim["older_bp"] is None
    assert "canonical_interval_mismatch" in claim["reason_codes"]


@pytest.mark.parametrize(
    "fields,expected",
    [
        (
            {
                "age_type": "cal BP",
                "low_value": 1200,
                "high_value": 1000,
                "time_start_bp": 1200,
                "time_end_bp": 1000,
            },
            (1000, 1200),
        ),
        (
            {
                "age_type": "cal BP",
                "low_value": 1000,
                "high_value": None,
                "time_start_bp": 1000,
                "time_end_bp": 1000,
            },
            (1000, 1000),
        ),
        (
            {
                "age_type": "cal BP",
                "low_value": "1000",
                "high_value": "1200",
                "time_start_bp": 1000,
                "time_end_bp": 1200,
            },
            (1000, 1200),
        ),
        (
            {
                "age_type": "AD",
                "low_value": 1750,
                "high_value": 1700,
                "time_start_bp": 200,
                "time_end_bp": 250,
            },
            (200, 250),
        ),
        (
            {
                "age_type": "BC",
                "low_value": 100,
                "high_value": 200,
                "time_start_bp": 2049,
                "time_end_bp": 2149,
            },
            (2049, 2149),
        ),
        (
            {"age_type": "cal BP", "time_start_bp": 1000, "time_end_bp": 1200},
            (1000, 1200),
        ),
    ],
)
def test_supported_and_legacy_intervals_keep_existing_behavior(
    fields: dict[str, object], expected: tuple[int, int]
) -> None:
    claim = _claim("dating", fields)
    assert claim["chronology_eligibility"] == "eligible"
    assert (claim["younger_bp"], claim["older_bp"]) == expected


@pytest.mark.parametrize(
    "native,reason",
    [
        ({"low_value": None, "high_value": None}, "canonical_interval_mismatch"),
        ({"low_value": "invalid", "high_value": 1200}, "invalid_native_interval"),
        ({"low_value": False, "high_value": 1200}, "invalid_native_interval"),
    ],
)
def test_present_but_unusable_native_bounds_are_refused(
    native: dict[str, object], reason: str
) -> None:
    claim = _claim(
        "dating",
        {"age_type": "cal BP", **native, "time_start_bp": 1000, "time_end_bp": 1200},
    )
    assert claim["chronology_eligibility"] == "refused"
    assert reason in claim["reason_codes"]


def test_invalid_row_does_not_refuse_independent_valid_row() -> None:
    rows = [
        {
            "site_id": 6468,
            "site_uuid": "fixture",
            "dating_range_rows": [
                {
                    "analysis_dating_range_id": 1,
                    "analysis_entity_id": 30,
                    "age_type": "cal BP",
                    "low_value": 1000,
                    "high_value": 1200,
                    "time_start_bp": 3000,
                    "time_end_bp": 3200,
                },
                {
                    "analysis_dating_range_id": 2,
                    "analysis_entity_id": 31,
                    "age_type": "cal BP",
                    "low_value": 1000,
                    "high_value": 1200,
                    "time_start_bp": 1000,
                    "time_end_bp": 1200,
                },
            ],
        }
    ]
    claims = normalize_sead_chronology_claims(
        rows, provenance_record_id="fixture", build_id="fixture", bounded=True
    )
    assert [claim["chronology_eligibility"] for claim in claims] == [
        "refused",
        "eligible",
    ]


def test_upper_only_qualified_bound_does_not_become_a_point() -> None:
    claim = _claim(
        "dating",
        {
            "age_type": "AD",
            "low_value": None,
            "high_value": 1558,
            "high_qualifier": "före",
            "time_start_bp": 392,
            "time_end_bp": 392,
        },
    )
    assert claim["chronology_eligibility"] == "refused"
    assert "qualified_one_sided_interval" in claim["reason_codes"]


def test_two_ended_qualifier_keeps_existing_interval_policy() -> None:
    claim = _claim(
        "dating",
        {
            "age_type": "cal BP",
            "low_value": 1000,
            "high_value": 1200,
            "high_qualifier": "±",
            "time_start_bp": 1000,
            "time_end_bp": 1200,
        },
    )
    assert claim["chronology_eligibility"] == "eligible"
