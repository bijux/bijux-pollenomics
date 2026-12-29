"""Keep unsupported signed historical years out of canonical SEAD ages."""

import json

import pytest

from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.chronology_records import (
    _build_dating_range_row,
)
from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.temporal import (
    _interval_from_relative_age_label,
    relative_period_source_interval,
    sead_dating_interval,
)
from bijux_pollenomics.collection.sources.sead.evidence.normalization import (
    normalize_sead_chronology_claims,
)
from bijux_pollenomics.collection.sources.sead.evidence.normalization.chronology_policy import (
    sead_claim_age_policy,
)


@pytest.mark.parametrize("era", ["BC", "BCE", "AD", "CE"])
@pytest.mark.parametrize("value", [-100, "-0.4", "+100", "−100", 0])
def test_numbered_historical_year_refuses_nonpositive_source(
    era: str, value: object
) -> None:
    source = {"low_value": value, "high_value": 1}
    assert sead_dating_interval(source, age_type=era) is None
    assert sead_dating_interval(source, age_type=era, bounded=True) is None
    policy = sead_claim_age_policy(
        "dating_range",
        {**source, "age_type": era, "time_start_bp": 1849, "time_end_bp": 1849},
    )
    assert policy["comparability_status"] == "refused"


@pytest.mark.parametrize(
    "label",
    [
        "CAL_-550_AD",
        "CAL_-1225_AD",
        "CAL_-950_AD",
        "CAL_-100_BC",
        "CAL_-550_CE",
        "CAL_-550_BCE",
        "CAL_+550_AD",
        "CAL_100-+50_BCE",
        "CAL_--550_CE",
        "CAL_-550_BCEjunk",
        "CAL_550_CE-",
        "CAL_550_BCE-",
        "CAL_0_AD",
        "CAL_100--50_AD",
    ],
)
def test_signed_era_labels_remain_unresolved(label: str) -> None:
    assert _interval_from_relative_age_label(label) is None
    assert relative_period_source_interval(
        {"cal_age_younger": 100, "cal_age_older": 200}, "calendar", label
    ) == (None, "unresolved")


@pytest.mark.parametrize("label", ["CAL_550_CE-", "CAL_550_BCE-"])
def test_open_era_labels_refuse_partial_source_bounds(label: str) -> None:
    assert relative_period_source_interval(
        {"cal_age_younger": 100, "cal_age_older": None}, "calendar_partial", label
    ) == (None, "unresolved")


def test_positive_historical_era_and_bp_zero_keep_their_conventions() -> None:
    assert sead_dating_interval({"low_value": 1, "high_value": 100}, age_type="BC") == (
        1950,
        2049,
    )
    assert sead_dating_interval({"low_value": 100, "high_value": 1}, age_type="AD") == (
        1850,
        1949,
    )
    assert sead_dating_interval(
        {"low_value": 0, "high_value": 0}, age_type="cal BP"
    ) == (0, 0)
    assert _interval_from_relative_age_label("CAL_1_BC") == (1950, 1950)
    for label in ("CAL_1200_AD", "CAL_1200_CE", "Medieval"):
        assert relative_period_source_interval(
            {"cal_age_younger": 100, "cal_age_older": 200}, "calendar", label
        ) == ((100, 200), "relative_age_bounds")
    assert (
        sead_dating_interval(
            {"low_value": -100, "high_value": -100}, age_type="astronomical"
        )
        is None
    )


def test_invalid_literal_survives_real_row_and_claim() -> None:
    raw = {
        "analysis_dating_range_id": 1,
        "analysis_value_id": 1,
        "low_value": "-0.4",
        "high_value": 1,
    }
    row = _build_dating_range_row(
        raw,
        age_type="AD",
        age_type_description="",
        uncertainty={},
        relation_identity={"analysis_entity_id": 1},
    )
    assert row["low_value"] == raw["low_value"]
    assert row["time_start_bp"] is None
    assert row["time_end_bp"] is None
    claim = json.loads(
        json.dumps(
            normalize_sead_chronology_claims(
                [{"site_id": 1, "site_uuid": "site-1", "dating_range_rows": [row]}],
                provenance_record_id="source",
                build_id="build",
            )
        )
    )[0]
    assert claim["source_age_value"]["low_value"] == raw["low_value"]
    assert claim["comparability_status"] == "refused"
