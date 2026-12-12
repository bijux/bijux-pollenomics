"""Full-download site geography must not depend on download order."""

from copy import deepcopy
from itertools import permutations
from typing import Any, cast

import pytest

from bijux_pollenomics.collection.sources.neotoma.country import (
    classify_neotoma_site_country,
)
from bijux_pollenomics.collection.sources.neotoma.site_inventory.service import (
    build_neotoma_site_rows_from_downloads,
)


def download(dataset_id: int, geography: object) -> dict[str, Any]:
    return {
        "site": {
            "siteid": 1,
            "geography": geography,
            "collectionunit": {
                "collectionunitid": dataset_id,
                "dataset": {"datasetid": dataset_id, "datasettype": "pollen"},
            },
        }
    }


def test_conflicting_full_download_geographies_refuse_in_both_orders() -> None:
    rows = [
        download(1, '{"type":"Point","coordinates":[14,57]}'),
        download(2, '{"type":"Point","coordinates":[18,57]}'),
    ]
    before = deepcopy(rows)

    def polygon(west: int, east: int) -> dict[str, Any]:
        return {
            "features": [
                {
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [
                            [[west, 50], [east, 50], [east, 60], [west, 60], [west, 50]]
                        ],
                    }
                }
            ]
        }

    boundaries = {"Sweden": polygon(10, 16), "Norway": polygon(16, 20)}
    assert [
        classify_neotoma_site_country(row["site"], (0, 0, 30, 80), boundaries)
        for row in rows
    ] == ["Sweden", "Norway"]
    errors = []
    for order in permutations(rows):
        with pytest.raises(ValueError, match="conflicting geography claims") as exc:
            build_neotoma_site_rows_from_downloads(order)
        errors.append(str(exc.value))
    assert errors[0] == errors[1]
    assert "14,57" in errors[0] and "18,57" in errors[0]
    assert rows == before


@pytest.mark.parametrize(
    "other",
    ['{ "coordinates": [14.0, 57e0], "type": "Point" }', None, ""],
)
def test_equivalent_or_missing_claim_retains_native_geography(other: object) -> None:
    source = '{"type":"Point","coordinates":[14,57]}'
    rows = [download(1, source), download(2, other)]
    results = [
        build_neotoma_site_rows_from_downloads(order) for order in permutations(rows)
    ]
    assert results[0] == results[1]
    assert results[0][0]["geography"] in (source, other)
    assert results[0][0]["geography"]
    units = cast(list[dict[str, Any]], results[0][0]["collectionunits"])
    assert sum(len(unit["datasets"]) for unit in units) == 2


@pytest.mark.parametrize(
    "other",
    [
        '{"type":"Point","coordinates":[14.000000000000001,57]}',
        '{"type":"Point","coordinates":[true,57]}',
        '{"type":"Point","coordinates":[14,57],"type":"Point"}',
        "malformed",
    ],
)
def test_distinct_or_ambiguous_claim_is_not_coerced_to_matching(other: str) -> None:
    rows = [download(1, '{"type":"Point","coordinates":[14,57]}'), download(2, other)]
    for order in permutations(rows):
        with pytest.raises(ValueError, match="conflicting geography claims"):
            build_neotoma_site_rows_from_downloads(order)
