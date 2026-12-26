"""Year-level source-date comparisons do not manufacture exact timestamps."""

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
