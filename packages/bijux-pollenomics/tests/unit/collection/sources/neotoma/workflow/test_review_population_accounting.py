"""Neotoma review populations and missing counts have explicit dispositions."""

from dataclasses import replace
from typing import Any, cast

import pytest

from bijux_pollenomics.collection.contracts.models import ContextPointRecord
from bijux_pollenomics.collection.sources.neotoma.review import (
    _render_review_csv,
    build_neotoma_temporal_review,
    render_neotoma_temporal_review_markdown,
)


def _point(identifier: str) -> ContextPointRecord:
    return ContextPointRecord(
        source="Neotoma",
        layer_key="neotoma-sites",
        layer_label="Sites",
        category="Pollen",
        country="Sweden",
        record_id=identifier,
        name="Site",
        latitude=59,
        longitude=18,
        geometry_type="Point",
        subtitle="",
        description="",
        source_url="",
        record_count=1,
        popup_rows=(),
    )


def test_review_null_temporal_text_is_not_a_literal_category_or_unit() -> None:
    record = replace(
        _point("1"),
        temporal_semantics={
            "comparability_posture": None,
            "temporal_window_label": None,
            "summary_label": None,
            "comparison_note": None,
        },
    )
    source = {
        "siteid": 1,
        "sitename": None,
        "age_ranges": [{"units": None}, {"units": "calibrated years BP"}],
    }
    review = cast(dict[str, Any], build_neotoma_temporal_review([source], [record]))
    assert review["comparability_posture_counts"] == {"unresolved": 1}
    row = review["rows"][0]
    assert (
        row["site_name"]
        == row["temporal_window_label"]
        == row["summary_label"]
        == row["comparison_note"]
        == ""
    )
    assert row["all_age_range_count"] == 2
    assert row["all_age_range_units"] == ["calibrated years BP"]
    assert row["source_bp_labelled_age_range_units"] == ["calibrated years BP"]


def test_review_population_is_exhaustive_and_counts_distinguish_unavailable() -> None:
    known: dict[str, object] = {
        "siteid": 1,
        "dataset_count": 0,
        "sample_count": 0,
        "chronology_count": 0,
    }
    unknown: dict[str, object] = {
        "siteid": 2,
        "age_ranges": [{"units": "calibrated years BP"}],
    }
    review = cast(
        dict[str, Any],
        build_neotoma_temporal_review([known, unknown], [_point("1"), _point("2")]),
    )
    assert review["schema_version"] == "neotoma-temporal-review.v6"
    assert review["source_site_denominator"] == 2
    assert review["governed_country_projected_site_count"] == 2
    assert review["excluded_site_count"] == 0
    by_id = {row["site_id"]: row for row in review["rows"]}
    assert (
        by_id["1"]["dataset_count"]
        == by_id["1"]["sample_count"]
        == by_id["1"]["compact_chronology_row_count"]
        == 0
    )
    assert (
        by_id["2"]["dataset_count"] is None
        and by_id["2"]["sample_count"] is None
        and by_id["2"]["compact_chronology_row_count"] is None
    )
    assert (
        review["coverage_summary"][
            "site_count_with_unavailable_compact_chronology_count"
        ]
        == 1
    )
    assert "unavailable" in _render_review_csv(review["rows"])
    assert "unavailable" in render_neotoma_temporal_review_markdown(review)
    excluded = cast(
        dict[str, Any], build_neotoma_temporal_review([known, unknown], [_point("1")])
    )
    assert (
        excluded["source_site_denominator"]
        == excluded["governed_country_projected_site_count"]
        + excluded["excluded_site_count"]
    )
    assert excluded["excluded_site_ids"] == ["2"]

    for source, projected in (
        ([known, known], []),
        ([known], [_point("1"), _point("1")]),
        ([known], [_point("2")]),
    ):
        with pytest.raises(ValueError, match="site"):
            build_neotoma_temporal_review(source, projected)
    # Numeric aliases must not create two identities for the same native site.
    with pytest.raises(ValueError, match="unique"):
        build_neotoma_temporal_review([known, {**known, "siteid": "01"}], [])
    for field in (
        "dataset_count",
        "sample_count",
        "chronology_count",
        "taxon_count",
        "analysis_unit_count",
    ):
        for invalid in (-1, False, "-1"):
            with pytest.raises(ValueError, match="count"):
                build_neotoma_temporal_review([{**known, field: invalid}], [])


def test_review_renderer_retains_legacy_v4_and_v5_contracts() -> None:
    for version in ("v4", "v5"):
        assert render_neotoma_temporal_review_markdown(
            {"schema_version": f"neotoma-temporal-review.{version}", "rows": []}
        )
        with pytest.raises(ValueError, match="requires v6"):
            render_neotoma_temporal_review_markdown(
                {
                    "schema_version": f"neotoma-temporal-review.{version}",
                    "rows": [{"dataset_count": None}],
                }
            )
