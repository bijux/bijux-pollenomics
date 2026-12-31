"""Year-level source-date comparisons do not manufacture exact timestamps."""

from decimal import localcontext

import pytest

from bijux_pollenomics_dev.source_completion.swedish_recent_ages.collection_dates import (
    collection_year_relation,
)


@pytest.mark.parametrize(
    ("point", "collection", "relation"),
    [
        (-50, "1997-02-01", "source_point_after_collection_year"),
        (-33.3, "1997-02-01", "source_point_before_collection_year"),
        (-47.5, "1997-02-01", "same_calendar_year_order_unresolved"),
        (-15.4, None, "collection_date_unavailable"),
        (-49.97366, "2001-04-01", "source_point_before_collection_year"),
        (-10, "1960", "collection_date_invalid_or_incomplete"),
        (-10, "1960-02-31", "collection_date_invalid_or_incomplete"),
    ],
)
def test_source_point_relation_uses_only_year_level(
    point: float, collection: str | None, relation: str
) -> None:
    result = collection_year_relation(point, collection)
    assert result["relation"] == relation
    assert result["chronology_selected"] is False
    assert result["scientific_admission"] is False


@pytest.mark.parametrize("point", [True, float("nan"), float("inf"), "10", None])
def test_invalid_age_points_are_refused(point: object) -> None:
    with pytest.raises(ValueError, match="finite"):
        collection_year_relation(point, "2000-01-01")


@pytest.mark.parametrize("precision", [3, 28])
@pytest.mark.parametrize(
    ("point", "year", "relation"),
    [
        (1e-30, 1950, "source_point_before_collection_year"),
        (0.0, 1950, "same_calendar_year_order_unresolved"),
        (-1e-30, 1950, "same_calendar_year_order_unresolved"),
        (-49.5, 2000, "source_point_before_collection_year"),
        (-50.0, 2000, "same_calendar_year_order_unresolved"),
        (-50.001, 2000, "same_calendar_year_order_unresolved"),
        (-50.999, 2000, "same_calendar_year_order_unresolved"),
        (-51.0, 2000, "source_point_after_collection_year"),
    ],
)
def test_calendar_year_edges_use_exact_bp_thresholds(
    precision: int, point: float, year: int, relation: str
) -> None:
    with localcontext() as context:
        context.prec = precision
        result = collection_year_relation(point, f"{year}-01-01")
    assert result["relation"] == relation
