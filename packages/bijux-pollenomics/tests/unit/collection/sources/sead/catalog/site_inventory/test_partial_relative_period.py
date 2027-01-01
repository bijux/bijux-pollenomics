"""Do not invent missing calendar endpoints for contextual periods."""

from copy import deepcopy

import pytest

from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.chronology_records import (
    _build_relative_period_row,
)
from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.refresh import (
    refresh_sead_repository_rows,
)


def _period(label: str, bounds: dict[str, object]) -> dict[str, object]:
    return _build_relative_period_row(
        {"relative_date_id": 7, "relative_age_id": 8},
        site_id=42,
        relative_age={"label": label, **bounds},
        method={},
        uncertainty={},
        relation_identity={"analysis_entity_id": 99},
    )


@pytest.mark.parametrize(
    ("label", "bounds"),
    [
        ("Quaternary", {"cal_age_younger": None, "cal_age_older": 2700000}),
        ("Post Reformation", {"cal_age_younger": None, "cal_age_older": 450}),
        ("unknown", {"cal_age_younger": 100, "cal_age_older": None}),
    ],
)
def test_partial_source_and_legacy_cache_do_not_create_point(
    label: str, bounds: dict[str, object]
) -> None:
    original = deepcopy(bounds)
    row = _period(label, bounds)
    assert row["source_age_bounds"] == original
    assert row["source_age_bounds_status"] == "calendar_partial"
    assert (row["time_start_bp"], row["time_end_bp"]) == (None, None)
    assert row["interval_source"] == "unresolved"
    assert row["relative_date_id"] == 7 and row["analysis_entity_id"] == 99
    legacy = deepcopy(row)
    legacy.update(
        source_age_bounds_status="calendar",
        time_start_bp=450,
        time_end_bp=450,
        interval_source="relative_age_bounds",
    )
    site: dict[str, object] = {"site_id": 42, "relative_period_rows": [legacy]}
    for _ in range(2):
        refresh_sead_repository_rows([site])
        assert legacy["source_age_bounds"] == original
        assert legacy["source_age_bounds_status"] == "calendar_partial"
        assert (legacy["time_start_bp"], legacy["time_end_bp"]) == (None, None)
        assert (site["time_start_bp"], site["time_end_bp"]) == (None, None)
        assert legacy["relative_date_id"] == 7 and legacy["analysis_entity_id"] == 99


def test_only_source_supported_or_consistent_encoded_intervals_survive() -> None:
    for bounds, expected in (
        ({"cal_age_younger": 0, "cal_age_older": 0}, (0, 0)),
        ({"cal_age_younger": 700, "cal_age_older": 750}, (700, 750)),
        ({"cal_age_younger": 700, "cal_age_older": None}, (700, 750)),
        ({"cal_age_younger": 701, "cal_age_older": None}, (None, None)),
        ({"cal_age_younger": 700.4, "cal_age_older": None}, (None, None)),
        ({"c14_age_younger": 700, "c14_age_older": 750}, (None, None)),
        ({"cal_age_younger": 700, "c14_age_older": 750}, (None, None)),
    ):
        row = _period("CAL_1200-1250_AD", bounds)
        assert (row["time_start_bp"], row["time_end_bp"]) == expected
    point = _period("CAL_1950_AD", {})
    assert (point["time_start_bp"], point["time_end_bp"]) == (0, 0)
    missing = _period("Quaternary", {})
    assert (missing["time_start_bp"], missing["time_end_bp"]) == (None, None)


def test_source_free_cache_preserves_legacy_point_and_keeps_encoded_label() -> None:
    rows: list[dict[str, object]] = [
        {
            "relative_date_id": 1,
            "relative_age_label": "Quaternary",
            "interval_source": "relative_age_bounds",
            "time_start_bp": 2700000,
            "time_end_bp": 2700000,
        },
        {
            "relative_date_id": 2,
            "relative_age_label": "CAL_1950_AD",
            "interval_source": "relative_age_bounds",
            "time_start_bp": None,
            "time_end_bp": None,
        },
    ]
    site: dict[str, object] = {"relative_period_rows": rows}
    refresh_sead_repository_rows([site])
    # The legacy cache lacks the native endpoint evidence needed to correct it.
    assert (rows[0]["time_start_bp"], rows[0]["time_end_bp"]) == (2700000, 2700000)
    assert rows[0]["interval_source"] == "relative_age_bounds"
    assert (rows[1]["time_start_bp"], rows[1]["time_end_bp"]) == (0, 0)
    assert rows[1]["interval_source"] == "encoded_relative_age_label"
    assert (site["contextual_time_start_bp"], site["contextual_time_end_bp"]) == (
        0,
        2700000,
    )
    assert site["numeric_time_start_bp"] is None


def test_source_free_single_cached_bound_is_not_copied() -> None:
    row: dict[str, object] = {
        "relative_age_label": "Quaternary",
        "time_start_bp": 2700000,
        "time_end_bp": None,
    }
    refresh_sead_repository_rows([{"relative_period_rows": [row]}])
    assert (row["time_start_bp"], row["time_end_bp"]) == (None, None)
    assert row["interval_source"] == "unresolved"


@pytest.mark.parametrize("fraction", [100.4, 100.5, 100.6, "100.5"])
def test_bounded_refresh_keeps_fractional_legacy_bounds_unresolved(
    fraction: object,
) -> None:
    row: dict[str, object] = {
        "relative_age_label": "CAL_1800-1850_AD",
        "time_start_bp": fraction,
        "time_end_bp": 150,
    }
    site: dict[str, object] = {"relative_period_rows": [row]}
    for _ in range(2):
        refresh_sead_repository_rows([site], bounded=True)
        assert row["unresolved_cached_time_bounds"] == {
            "time_start_bp": fraction,
            "time_end_bp": 150,
        }
        assert (row["time_start_bp"], row["time_end_bp"]) == (None, None)
        assert row["interval_source"] == "unresolved"
        assert (site["contextual_time_start_bp"], site["contextual_time_end_bp"]) == (
            None,
            None,
        )


def test_bounded_refresh_accepts_exact_legacy_cached_bounds() -> None:
    row: dict[str, object] = {
        "relative_age_label": "Quaternary",
        "time_start_bp": "100.0",
        "time_end_bp": 150,
    }
    site: dict[str, object] = {"relative_period_rows": [row]}
    refresh_sead_repository_rows([site], bounded=True)
    assert (row["time_start_bp"], row["time_end_bp"]) == (100, 150)
    assert "unresolved_cached_time_bounds" not in row
