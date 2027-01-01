"""Compare an obsolete point with the same site's contextual projection."""

from copy import deepcopy

import pytest

from bijux_pollenomics.collection.exports.context_points import context_points_geojson
from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.chronology_records import (
    _build_relative_period_row,
)
from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.refresh import (
    refresh_sead_repository_rows,
)
from bijux_pollenomics.collection.sources.sead.evidence.normalization.site_context import (
    normalize_sead_rows,
)
from bijux_pollenomics.reporting.map_document.evidence_projection.sead.partial_period_comparison import (
    _declared_interval_disposition,
    compare_partial_period_sites,
)


def inputs():
    period = _build_relative_period_row(
        {"relative_date_id": 7, "relative_age_id": 390},
        site_id=1,
        relative_age={
            "label": "Quaternary",
            "cal_age_younger": None,
            "cal_age_older": 2700000,
        },
        method={},
        uncertainty={},
        relation_identity={},
    )
    period.pop("source_age_bounds", None)
    period.pop("source_age_bounds_status", None)
    period.update(
        interval_source="relative_age_bounds",
        time_start_bp=2700000,
        time_end_bp=2700000,
    )
    site = {
        "site_id": 1,
        "site_uuid": "site-1",
        "site_name": "Example",
        "latitude_dd": 59.0,
        "longitude_dd": 18.0,
        "relative_period_rows": [period],
    }
    refresh_sead_repository_rows([site])
    boundaries = {
        "Sweden": {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [
                            [[10, 55], [25, 55], [25, 70], [10, 70], [10, 55]]
                        ],
                    },
                    "properties": {"name": "Sweden"},
                }
            ],
        }
    }
    retained = context_points_geojson(normalize_sead_rows([site], boundaries))
    cache = {"source": "SEAD", "row_count": 1, "rows": [site]}
    reconciliation = {
        "schema_version": "sead-source-bound-partial-period-reconciliation.v1",
        "site_count": 1,
        "sites": [
            {
                "site_id": 1,
                "site_uuid": "site-1",
                "previous": [2700000, 2700000],
                "refreshed_baseline": [2700000, 2700000],
                "revised": [None, None],
            }
        ],
    }
    return cache, retained, reconciliation, boundaries


def test_comparison_uses_native_projection_without_mutating_inputs():
    args = inputs()
    original = deepcopy(args)
    result = compare_partial_period_sites(*args)
    assert args == original
    [site] = result["sites"]
    assert site["retained"]["declared_interval_bp"] == [2700000, 2700000]
    assert site["retained"]["interval_bp"] is None
    assert site["refreshed"]["declared_interval_bp"] == [2700000, 2700000]
    assert site["refreshed"]["admission"] == "contextual"
    assert site["reconciled"]["admission"] == "contextual"
    assert site["reconciled"]["summary_label"] == "Quaternary"
    assert site["reconciled"]["time_label"] == ""
    assert site["declared_interval_disposition"] == "withdrawn"
    assert "caller validates" in result["scope"]


@pytest.mark.parametrize(
    ("before", "after", "admission", "expected"),
    [
        ([100, 200], [100, 200], "contextual", "unchanged"),
        ([100, 200], [101, 200], "contextual", "changed"),
        ([100, 200], [None, None], "contextual", "withdrawn"),
        ([None, None], [100, 200], "contextual", "introduced"),
        ([None, None], [None, None], "contextual", "unavailable"),
        ([100, 200], [100, 200], "refused", "incomparable"),
    ],
)
def test_declared_interval_disposition_does_not_imply_admitted_support(
    before, after, admission, expected
):
    retained = {"declared_interval_bp": before, "admission": admission}
    reconciled = {"declared_interval_bp": after, "admission": "contextual"}
    assert _declared_interval_disposition(retained, reconciled) == expected


@pytest.mark.parametrize(
    "mutation",
    [
        "uuid",
        "retained_bounds",
        "baseline",
        "partial",
        "duplicate",
        "geography",
        "boolean_count",
    ],
)
def test_comparison_refuses_unmatched_or_incomplete_site_changes(mutation):
    cache, retained, reconciliation, boundaries = inputs()
    change = reconciliation["sites"][0]
    if mutation == "uuid":
        change["site_uuid"] = "other"
    elif mutation == "retained_bounds":
        change["previous"] = [0, 0]
    elif mutation == "baseline":
        change["refreshed_baseline"] = [0, 0]
    elif mutation == "partial":
        change["revised"] = [None, 42]
    elif mutation == "geography":
        retained["features"][0]["geometry"]["coordinates"][0] = 19
    elif mutation == "boolean_count":
        cache["row_count"] = True
    else:
        reconciliation["sites"].append(deepcopy(change))
        reconciliation["site_count"] += 1
    with pytest.raises(ValueError):
        compare_partial_period_sites(cache, retained, reconciliation, boundaries)


def test_complete_reconciled_context_stays_outside_the_time_filter():
    cache, retained, reconciliation, boundaries = inputs()
    reconciliation["sites"][0]["revised"] = [100, 200]
    [site] = compare_partial_period_sites(cache, retained, reconciliation, boundaries)[
        "sites"
    ]
    assert site["reconciled"]["admission"] == "contextual"
    assert site["reconciled"]["declared_interval_bp"] == [100, 200]
    assert site["reconciled"]["interval_bp"] is None
    assert site["reconciled"]["time_label"] == ""


def test_historical_comparison_preserves_signed_label_baseline():
    cache, retained, reconciliation, boundaries = inputs()
    cache["rows"][0]["relative_period_rows"][0]["relative_age_label"] = "CAL_-550_AD"
    [site] = compare_partial_period_sites(cache, retained, reconciliation, boundaries)[
        "sites"
    ]
    assert site["refreshed"]["declared_interval_bp"] == [2700000, 2700000]
    assert site["refreshed"]["interval_bp"] is None
    assert site["reconciled"]["admission"] == "contextual"
