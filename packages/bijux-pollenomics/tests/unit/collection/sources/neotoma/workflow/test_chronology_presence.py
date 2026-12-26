"""Live source publication must not turn absent chronology populations into zero."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest

from bijux_pollenomics.collection.sources.neotoma import collection
from bijux_pollenomics.collection.sources.neotoma.site_inventory.source_projection import (
    require_download_chronology_populations,
)

from .native_products import collect


def _selected_inventory():
    return [
        {
            "site": {
                "siteid": 1,
                "collectionunitid": 2,
                "datasets": [
                    {"datasetid": 201, "datasettype": "pollen", "database": "fixture"}
                ],
            }
        }
    ]


def _qualify(download):
    site = download["site"]
    for dataset in (site["dataset"], site["collectionunit"]["dataset"]):
        dataset.update(datasettype="pollen", database="fixture")
    return download


@pytest.mark.parametrize("chronologies", [None, "missing", "invalid", [None]])
def test_live_fetch_refuses_unavailable_chronology_population(
    monkeypatch: pytest.MonkeyPatch, chronologies: object
) -> None:
    unit: dict[str, object] = {
        "collectionunitid": 2,
        "dataset": {"datasetid": 201, "samples": []},
    }
    if chronologies != "missing":
        unit["chronologies"] = chronologies
    download = {
        "site": {"siteid": 1, "dataset": {"datasetid": 201}, "collectionunit": unit}
    }
    monkeypatch.setattr(
        collection,
        "fetch_neotoma_dataset_inventory_rows",
        lambda _: _selected_inventory(),
    )
    monkeypatch.setattr(
        collection, "filter_neotoma_dataset_inventory_rows", lambda rows, **_: rows
    )
    monkeypatch.setattr(collection, "extract_neotoma_dataset_ids", lambda _: [201])
    monkeypatch.setattr(
        collection,
        "fetch_neotoma_dataset_response_batches",
        lambda _: {201: [_qualify(download)]},
    )
    with pytest.raises(ValueError, match="chronology population"):
        collection.fetch_neotoma_pollen_rows((4, 54, 35, 72), {})


@pytest.mark.parametrize(
    "chronologies,expected", [([], 0), ([{"chronology": {"chronologyid": 3}}], 1)]
)
def test_live_fetch_accepts_explicit_chronology_populations(
    monkeypatch: pytest.MonkeyPatch, chronologies: list[object], expected: int
) -> None:
    download = {
        "site": {
            "siteid": 1,
            "dataset": {"datasetid": 201},
            "collectionunit": {
                "collectionunitid": 2,
                "dataset": {"datasetid": 201, "samples": []},
                "chronologies": copy.deepcopy(chronologies),
            },
        }
    }
    monkeypatch.setattr(
        collection,
        "fetch_neotoma_dataset_inventory_rows",
        lambda _: _selected_inventory(),
    )
    monkeypatch.setattr(
        collection, "filter_neotoma_dataset_inventory_rows", lambda rows, **_: rows
    )
    monkeypatch.setattr(collection, "extract_neotoma_dataset_ids", lambda _: [201])
    monkeypatch.setattr(
        collection,
        "fetch_neotoma_dataset_response_batches",
        lambda _: {201: [_qualify(download)]},
    )
    result = collection.fetch_neotoma_pollen_rows((4, 54, 35, 72), {})
    assert result[0]["chronology_count"] == expected


@pytest.mark.parametrize("unit_chronologies,expected", [(None, 1), ([], 0)])
def test_live_fetch_keeps_collection_unit_precedence(
    monkeypatch: pytest.MonkeyPatch, unit_chronologies: object, expected: int
) -> None:
    download = {
        "site": {
            "siteid": 1,
            "dataset": {"datasetid": 201},
            "chronologies": [{"chronology": {"chronologyid": 3}}],
            "collectionunit": {
                "collectionunitid": 2,
                "dataset": {"datasetid": 201, "samples": []},
                "chronologies": unit_chronologies,
            },
        }
    }
    monkeypatch.setattr(
        collection,
        "fetch_neotoma_dataset_inventory_rows",
        lambda _: _selected_inventory(),
    )
    monkeypatch.setattr(
        collection, "filter_neotoma_dataset_inventory_rows", lambda rows, **_: rows
    )
    monkeypatch.setattr(collection, "extract_neotoma_dataset_ids", lambda _: [201])
    monkeypatch.setattr(
        collection,
        "fetch_neotoma_dataset_response_batches",
        lambda _: {201: [_qualify(download)]},
    )
    result = collection.fetch_neotoma_pollen_rows((4, 54, 35, 72), {})
    assert result[0]["chronology_count"] == expected


@pytest.mark.parametrize(
    "site",
    [
        {"collectionunit": {}},
        {"collectionunit": {"chronologies": None}, "chronologies": None},
        {"collectionunit": {"chronologies": "unknown"}},
        {"collectionunit": {"chronologies": "unknown"}, "chronologies": []},
        {"collectionunit": {"chronologies": [{"chronologyid": 1}, None]}},
    ],
)
def test_unknown_or_malformed_populations_are_refused(site: dict[str, object]) -> None:
    with pytest.raises(ValueError, match="chronology population"):
        require_download_chronology_populations([{"site": site}])


@pytest.mark.parametrize(
    "site",
    [
        {"collectionunit": {"chronologies": []}},
        {"collectionunit": {"chronologies": []}, "chronologies": "unused"},
        {"collectionunit": {"chronologies": [{"chronology": {"chronologyid": None}}]}},
        {"collectionunit": {}, "chronologies": []},
        {
            "collectionunit": {"chronologies": None},
            "chronologies": [{"chronologyid": 1}],
        },
    ],
)
def test_explicit_arrays_and_existing_fallback_are_accepted(
    site: dict[str, object],
) -> None:
    require_download_chronology_populations([{"site": site}])


def test_missing_chronologies_cannot_publish_or_touch_sentinel(
    tmp_path: Path, source: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    sentinel = tmp_path / "prior-evidence.txt"
    sentinel.write_text("prior source evidence")
    monkeypatch.setattr(
        collection,
        "fetch_neotoma_dataset_response_batches",
        lambda _: {
            201: [
                {
                    "site": {
                        "siteid": 1,
                        "dataset": {
                            "datasetid": 201,
                            "datasettype": "pollen",
                            "database": "fixture",
                        },
                        "collectionunit": {
                            "collectionunitid": 2,
                            "dataset": {
                                "datasetid": 201,
                                "datasettype": "pollen",
                                "database": "fixture",
                                "samples": [],
                            },
                        },
                    }
                }
            ]
        },
    )
    final = tmp_path / "neotoma"
    with pytest.raises(ValueError, match="chronology population"):
        collect(final)
    assert source == ["inventory"]
    assert sentinel.read_text() == "prior source evidence"
    assert not final.exists()
    assert not (
        tmp_path / ".neotoma.staging/raw/neotoma_pollen_dataset_inventory.json"
    ).exists()
