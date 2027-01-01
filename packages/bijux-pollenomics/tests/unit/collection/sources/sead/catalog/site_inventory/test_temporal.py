"""Numbered calendar year zero must not become a date or an absent endpoint."""

from __future__ import annotations

import json

import pytest

from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.chronology_records import (
    _build_dating_range_row,
    _build_dendro_date_row,
    _dendro_date_interval,
)
from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.temporal import (
    _interval_from_relative_age_label,
    sead_dating_interval,
)
from bijux_pollenomics.collection.sources.sead.evidence.normalization import (
    normalize_sead_chronology_claims,
)
from bijux_pollenomics.collection.sources.sead.evidence.normalization.chronology_policy import (
    sead_claim_age_policy,
)
from bijux_pollenomics.collection.sources.sead.evidence.normalization.temporal_evidence import (
    group_site_temporal_rows,
)
from bijux_pollenomics.core.temporal_semantics import admit_bp_interval


@pytest.mark.parametrize("value", (-0.4, "-0.4", -0.01, "-1e-400"))
@pytest.mark.parametrize("field", ("low_value", "high_value"))
def test_negative_fractional_bp_cannot_become_source_zero(
    value: object, field: str
) -> None:
    source = {
        "analysis_dating_range_id": 1,
        "analysis_value_id": 1,
        "low_value": 0,
        "high_value": 1,
    }
    source[field] = value
    row = _build_dating_range_row(
        source,
        age_type="cal BP",
        age_type_description="",
        uncertainty={},
        relation_identity={},
    )
    assert row[field] == value
    assert row["time_start_bp"] is None
    assert row["time_end_bp"] is None
    policy = sead_claim_age_policy("dating_range", row)
    assert policy["comparability_status"] == "refused"
    assert "negative_bp" in policy["reason_codes"]
    assert group_site_temporal_rows({"dating_range_rows": [row]}) == []


@pytest.mark.parametrize("value", (-0.4, "-0.4", "-1e-400"))
def test_negative_fractional_bp_claim_not_reclassified_as_comparable(
    value: object,
) -> None:
    policy = sead_claim_age_policy(
        "dating_range", {"age_type": "cal BP", "time_start_bp": value, "time_end_bp": 1}
    )
    assert policy["comparability_status"] == "refused"
    assert "negative_bp" in policy["reason_codes"]


def test_fractional_ce_after_1950_cannot_become_zero_bp() -> None:
    source = {
        "analysis_dating_range_id": 1,
        "analysis_value_id": 1,
        "low_value": 1950.4,
        "high_value": 1950,
    }
    row = _build_dating_range_row(
        source,
        age_type="CE",
        age_type_description="",
        uncertainty={},
        relation_identity={},
    )
    assert row["low_value"] == 1950.4
    assert row["time_start_bp"] is None
    assert row["time_end_bp"] is None
    policy = sead_claim_age_policy("dating_range", row)
    assert policy["comparability_status"] == "refused"
    assert "negative_bp" in policy["reason_codes"]


@pytest.mark.parametrize(
    ("age_type", "source_value"), [("cal BP", -0.4), ("AD", 1950.4)]
)
def test_refused_source_year_survives_claim_serialization(
    age_type: str, source_value: float
) -> None:
    source = {
        "analysis_dating_range_id": 1,
        "analysis_value_id": 1,
        "low_value": source_value,
        "high_value": 0 if age_type == "cal BP" else 1950,
    }
    row = _build_dating_range_row(
        source,
        age_type=age_type,
        age_type_description="",
        uncertainty={},
        relation_identity={"analysis_entity_id": 1},
    )
    claims = normalize_sead_chronology_claims(
        [{"site_id": 1, "site_uuid": "site-1", "dating_range_rows": [row]}],
        provenance_record_id="source",
        build_id="build",
    )
    claim = json.loads(json.dumps(claims))[0]
    assert claim["source_age_value"]["low_value"] == source_value
    assert claim["comparability_status"] == "refused"
    assert "negative_bp" in claim["reason_codes"]
    assert claim["younger_bp"] is None
    assert claim["older_bp"] is None


def test_negative_fractional_dendro_retains_source_and_refuses_interval() -> None:
    source = {
        "dendro_date_id": 1,
        "analysis_entity_id": 1,
        "age_younger": -0.4,
        "age_older": 1,
    }
    interval = _dendro_date_interval(source, age_type="cal BP")
    row = _build_dendro_date_row(
        source,
        age_type="cal BP",
        interval=interval,
        uncertainty={},
        relation_identity={},
    )
    assert row["age_younger"] == -0.4
    assert row["time_start_bp"] is None
    assert row["time_end_bp"] is None
    policy = sead_claim_age_policy("dendrochronology", row)
    assert policy["comparability_status"] == "refused"
    assert "negative_bp" in policy["reason_codes"]


def test_positive_fractional_bp_keeps_existing_rounding_policy() -> None:
    assert sead_dating_interval(
        {"low_value": 0.4, "high_value": 1.4}, age_type="cal BP"
    ) == (0, 1)


@pytest.mark.parametrize("age_type", ["cal BP", "AD", "BC"])
@pytest.mark.parametrize("fraction", [100.4, 100.5, 100.6, "100.5"])
def test_bounded_epoch_refuses_fractional_years_without_rounding(
    age_type: str, fraction: object
) -> None:
    assert (
        sead_dating_interval(
            {"low_value": fraction, "high_value": 200}, age_type=age_type, bounded=True
        )
        is None
    )
    assert (
        sead_dating_interval(
            {"low_value": 100, "high_value": 200}, age_type=age_type, bounded=True
        )
        is not None
    )
    row = _build_dating_range_row(
        {
            "analysis_dating_range_id": 1,
            "analysis_value_id": 1,
            "low_value": fraction,
            "high_value": 200,
        },
        age_type=age_type,
        age_type_description="",
        uncertainty={},
        relation_identity={},
        bounded=True,
    )
    assert row["low_value"] == fraction
    assert row["time_start_bp"] is None and row["time_end_bp"] is None


@pytest.mark.parametrize(
    "age_type",
    (
        "AD",
        "CE",
        "anno domini",
        "common era",
        "BC",
        "BCE",
        "before christ",
        "before common era",
    ),
)
@pytest.mark.parametrize("year", (0, "0", 0.0, 0.4, -0.4))
@pytest.mark.parametrize("other", (None, 1, 1950))
def test_year_zero_refuses_the_whole_calendar_interval(
    age_type: str, year: object, other: object
) -> None:
    for low, high in ((year, other), (other, year)):
        assert (
            sead_dating_interval(
                {"low_value": low, "high_value": high}, age_type=age_type
            )
            is None
        )


@pytest.mark.parametrize(
    "label",
    (
        "CAL_0_AD",
        "CAL_0_BC",
        "CAL_0_AD-",
        "CAL_0_BC-",
        "CAL_0-1_AD",
        "CAL_1-0_BC",
        "CAL_1-0_AD-",
        "CAL_1-0_BC-",
    ),
)
def test_encoded_calendar_year_zero_is_not_replaced_by_zero_bp(label: str) -> None:
    assert _interval_from_relative_age_label(label) is None


@pytest.mark.parametrize(
    "era,year,bp",
    (("CE", 1, 1949), ("BCE", 1, 1950), ("CE", 1950, 0), ("CE", 2000, -50)),
)
def test_valid_calendar_spacing_native_modern_dates_and_missing_bounds_remain(
    era: str, year: int, bp: int
) -> None:
    for low, high in ((year, year), (None, year), (year, None)):
        assert sead_dating_interval(
            {"low_value": low, "high_value": high}, age_type=era
        ) == (bp, bp)
    assert admit_bp_interval(bp, bp).refusal_reason_code == (
        "negative_bp" if bp < 0 else ""
    )


def test_bp_zero_and_valid_encoded_dates_are_unchanged() -> None:
    assert sead_dating_interval(
        {"low_value": 0, "high_value": None}, age_type="cal BP"
    ) == (0, 0)
    assert _interval_from_relative_age_label("CAL_PERIOD_0_0_BP") == (0, 0)
    assert _interval_from_relative_age_label("CAL_1950_AD") == (0, 0)
    assert _interval_from_relative_age_label("CAL_2000_AD") == (-50, -50)
    assert _interval_from_relative_age_label("CAL_1_BC") == (1950, 1950)
    assert _interval_from_relative_age_label("CAL_1242_AD-") is None


@pytest.mark.parametrize("field", ["age", "error_younger", "error_older"])
@pytest.mark.parametrize("fraction", [100.4, 100.5, 100.6, "100.5"])
def test_bounded_geochronology_preserves_fraction_and_refuses_integer_interval(
    field: str, fraction: object
) -> None:
    from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.chronology_records import (
        _build_geochronology_row,
        _geochronology_interval,
    )
    from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.refresh import (
        refresh_sead_repository_rows,
    )

    source: dict[str, object] = {
        "geochron_id": 1,
        "analysis_entity_id": 2,
        "age": 1000,
        "error_younger": 20,
        "error_older": 30,
    }
    source[field] = fraction
    assert _geochronology_interval(source, bounded=True) is None
    row = _build_geochronology_row(
        source, interval=None, uncertainty={}, relation_identity={}, bounded=True
    )
    assert row[field] == fraction
    site = {"site_id": 1, "geochronology_rows": [row]}
    refresh_sead_repository_rows([site], bounded=True)
    assert row[field] == fraction
    assert (row["time_start_bp"], row["time_end_bp"]) == (None, None)


def test_bounded_geochronology_retains_exact_integral_interval() -> None:
    from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.chronology_records import (
        _geochronology_interval,
    )

    assert _geochronology_interval(
        {"age": 1000, "error_younger": 20.0, "error_older": 30}, bounded=True
    ) == (980, 1030)


@pytest.mark.parametrize("missing_field", ["error_older", "error_younger"])
@pytest.mark.parametrize("value", [None, True, "not-an-error"])
def test_bounded_geochronology_does_not_infer_zero_uncertainty(
    missing_field: str, value: object
) -> None:
    from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.chronology_records import (
        _geochronology_interval,
    )

    source: dict[str, object] = {"age": 1000, "error_younger": 20, "error_older": 30}
    source[missing_field] = value
    assert _geochronology_interval(source, bounded=True) is None
    source[missing_field] = 0
    assert _geochronology_interval(source, bounded=True) is not None
