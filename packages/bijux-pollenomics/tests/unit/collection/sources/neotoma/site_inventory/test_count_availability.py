"""Unavailable source populations remain distinct from explicit empty arrays."""

from __future__ import annotations

from typing import Any, cast

import pytest

from bijux_pollenomics.collection.sources.neotoma.context_points.projection import (
    normalize_neotoma_rows,
)
from bijux_pollenomics.collection.sources.neotoma.review import (
    _render_review_csv,
    build_neotoma_temporal_review,
    render_neotoma_temporal_review_markdown,
)
from bijux_pollenomics.collection.sources.neotoma.site_inventory import (
    build_neotoma_site_rows_from_downloads,
    build_neotoma_site_snapshot_rows,
)


def _download(dataset_id: int, samples: object) -> dict[str, Any]:
    dataset: dict[str, Any] = {"datasetid": dataset_id, "datasettype": "pollen"}
    if samples is not _MISSING:
        dataset["samples"] = samples
    return {
        "site": {
            "siteid": 1,
            "sitename": "Fixture",
            "geography": '{"type":"Point","coordinates":[13.6,55.9]}',
            "collectionunit": {"collectionunitid": 2, "dataset": dataset},
        }
    }


_MISSING = object()


@pytest.mark.parametrize("population", [_MISSING, None, "invalid"])
def test_missing_or_invalid_samples_do_not_become_zero_or_partial(
    population: object,
) -> None:
    complete = _download(
        3,
        [
            {
                "sampleid": 11,
                "analysisunitid": 21,
                "datum": [{"taxonid": 31, "variablename": "Betula"}],
            }
        ],
    )
    rows = build_neotoma_site_rows_from_downloads([complete, _download(4, population)])
    assert rows[0]["sample_count"] is None
    assert rows[0]["analysis_unit_count"] is None
    assert rows[0]["taxon_count"] is None
    assert rows[0]["count_availability_schema"] == "neotoma-site-count-availability.v1"
    snapshot = build_neotoma_site_snapshot_rows(rows)[0]
    by_id = {
        d["datasetid"]: d
        for u in cast(Any, snapshot["collectionunits"])
        for d in u["datasets"]
    }
    assert by_id[3]["sample_count"] == 1
    assert by_id[4]["sample_count"] is None
    assert by_id[4]["taxon_count"] is None
    assert by_id[4]["count_availability_schema"] == "neotoma-site-count-availability.v1"
    review = build_neotoma_temporal_review(rows, [])
    assert review["schema_version"] == "neotoma-temporal-review.v5"
    assert cast(Any, review["rows"])[0]["sample_count"] is None
    assert "unavailable" in _render_review_csv(review["rows"])
    assert render_neotoma_temporal_review_markdown(review)


def test_explicit_empty_population_remains_zero_and_v4() -> None:
    rows = build_neotoma_site_rows_from_downloads([_download(3, [])])
    assert rows[0]["sample_count"] == 0
    assert rows[0]["taxon_count"] == 0
    assert "count_availability_schema" not in rows[0]
    review = build_neotoma_temporal_review(rows, [])
    assert review["schema_version"] == "neotoma-temporal-review.v4"
    assert cast(Any, review["rows"])[0]["sample_count"] == 0


def test_legacy_numeric_zero_remains_zero() -> None:
    review = build_neotoma_temporal_review([{"siteid": 1, "sample_count": 0}], [])
    assert review["schema_version"] == "neotoma-temporal-review.v4"
    assert cast(Any, review["rows"])[0]["sample_count"] == 0


def test_review_renderer_refuses_unknown_schema_or_null_v4_count() -> None:
    for payload in (
        {"schema_version": "neotoma-temporal-review.v99", "rows": []},
        {
            "schema_version": "neotoma-temporal-review.v4",
            "rows": [{"sample_count": None}],
        },
    ):
        with pytest.raises(ValueError, match="temporal review"):
            render_neotoma_temporal_review_markdown(cast(dict[str, object], payload))


@pytest.mark.parametrize("marker", ["unknown", None])
def test_review_refuses_null_count_without_known_availability_contract(
    marker: str | None,
) -> None:
    row: dict[str, object] = {"siteid": 1, "sample_count": None}
    if marker is not None:
        row["count_availability_schema"] = marker
    with pytest.raises(ValueError, match="count availability"):
        build_neotoma_temporal_review([row], [])


@pytest.mark.parametrize("value", ["0", False, -1])
def test_versioned_unavailable_record_refuses_malformed_count(value: object) -> None:
    row = {
        "siteid": 1,
        "sample_count": None,
        "analysis_unit_count": None,
        "taxon_count": value,
        "count_availability_schema": "neotoma-site-count-availability.v1",
    }
    with pytest.raises(ValueError, match="count availability"):
        build_neotoma_temporal_review([row], [])


def test_missing_datum_marks_taxon_count_unavailable() -> None:
    rows = build_neotoma_site_rows_from_downloads([_download(3, [{"sampleid": 11}])])
    assert rows[0]["sample_count"] == 1
    assert rows[0]["taxon_count"] is None


def test_map_exposes_unavailable_counts_without_claiming_zero() -> None:
    rows = build_neotoma_site_rows_from_downloads([_download(3, _MISSING)])
    boundaries = {
        "Sweden": {
            "features": [
                {
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [
                            [[10, 55], [25, 55], [25, 70], [10, 70], [10, 55]]
                        ],
                    }
                }
            ]
        }
    }
    records = normalize_neotoma_rows(rows, (4, 54, 35, 72), boundaries)
    assert len(records) == 1
    popup = dict(records[0].popup_rows)
    assert popup["Samples"] == "unavailable"
    assert popup["Taxa"] == "unavailable"
    rows[0]["count_availability_schema"] = "unknown"
    with pytest.raises(ValueError, match="count availability"):
        normalize_neotoma_rows(rows, (4, 54, 35, 72), boundaries)
