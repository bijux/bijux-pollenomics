"""Boundary provenance keeps LandClim site sources distinct."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from bijux_pollenomics.collection.sources.boundaries.review.loaders.landclim import (
    _load_landclim_points,
)

from tests.support.geography import SWEDEN_BOUNDARIES
from tests.support.workbooks import write_xlsx


SOURCES = {
    "900966": ("marquer_2017_reveals_taxa_grid_cells.xlsx", "Metadata:Example"),
    "897303": ("landclim_i_land_cover_types.xlsx", "SiteData:Example"),
    "937075": ("landclim_ii_site_metadata.xlsx", "LANDCLIMII metadata file:sequence"),
}


@pytest.fixture(autouse=True)
def _fixture_boundary(monkeypatch: pytest.MonkeyPatch) -> None:
    from bijux_pollenomics.collection.sources.boundaries.review.loaders import landclim

    monkeypatch.setattr(
        landclim, "load_repository_country_boundaries", lambda _root: SWEDEN_BOUNDARIES
    )


def _fixture(root: Path, *, dataset: str, path: str, locator: str, doi: str) -> None:
    normalized = root / "data/landclim/normalized/nordic_pollen_site_sequences.geojson"
    normalized.parent.mkdir(parents=True, exist_ok=True)
    raw = root / "data/landclim/raw"
    raw.mkdir(parents=True, exist_ok=True)
    for filename, _ in SOURCES.values():
        (raw / filename).write_bytes(filename.encode())
    write_xlsx(
        raw / SOURCES["897303"][0],
        {
            "SiteData": [
                [
                    "Country",
                    "Site",
                    "Archive",
                    "Lat",
                    "Lon",
                    "Elevation",
                    "Area",
                    "Basin",
                ],
                ["", "", "", "", "", "", "", ""],
                ["SWE", "Example", "EPD", "59.0", "18.0", "", "", "L"],
            ]
        },
    )
    identity = (
        "sequence"
        if dataset == "937075"
        else "Example:59.000000:18.000000"
        if dataset == "897303"
        else "Example"
    )
    record = {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [18, 59]},
        "properties": {
            "record_id": f"{dataset}:{identity}",
            "name": "Example",
            "country": "Sweden",
            "source_url": doi,
            "temporal_semantics": {
                "provenance_path": path,
                "provenance_locator": locator,
            },
        },
    }
    normalized.write_text(
        json.dumps({"type": "FeatureCollection", "features": [record]})
    )


@pytest.mark.parametrize("dataset", sorted(SOURCES))
def test_site_lineage_names_its_declared_dataset_workbook(
    tmp_path: Path, dataset: str
) -> None:
    filename, locator = SOURCES[dataset]
    path = f"data/landclim/raw/{filename}"
    _fixture(
        tmp_path,
        dataset=dataset,
        path=path,
        locator=locator,
        doi=f"https://doi.org/10.1594/PANGAEA.{dataset}",
    )
    _, points, artifacts = _load_landclim_points(tmp_path)
    assert points[0].lineage[1] == {
        "path": path,
        "locator": locator,
        "role": "source_native_workbook",
    }
    assert {row["path"] for row in artifacts} == {
        "data/landclim/normalized/nordic_pollen_site_sequences.geojson",
        path,
    }


@pytest.mark.parametrize(
    "fault", ["unknown", "wrong_path", "wrong_locator", "wrong_doi"]
)
def test_site_lineage_refuses_unknown_or_conflicting_source(
    tmp_path: Path, fault: str
) -> None:
    dataset = "999999" if fault == "unknown" else "900966"
    filename, locator = SOURCES["900966"]
    path = f"data/landclim/raw/{filename}"
    if fault == "wrong_path":
        path = "data/landclim/raw/landclim_i_land_cover_types.xlsx"
    if fault == "wrong_locator":
        locator = "Metadata:Other"
    doi = (
        "https://doi.org/10.1594/PANGAEA.897303"
        if fault == "wrong_doi"
        else f"https://doi.org/10.1594/PANGAEA.{dataset}"
    )
    _fixture(tmp_path, dataset=dataset, path=path, locator=locator, doi=doi)
    with pytest.raises(ValueError, match="LandClim"):
        _load_landclim_points(tmp_path)


def test_mixed_datasets_record_every_distinct_workbook(tmp_path: Path) -> None:
    features = []
    for dataset, (filename, locator) in SOURCES.items():
        _fixture(
            tmp_path,
            dataset=dataset,
            path=f"data/landclim/raw/{filename}",
            locator=locator,
            doi=f"https://doi.org/10.1594/PANGAEA.{dataset}",
        )
        normalized = (
            tmp_path / "data/landclim/normalized/nordic_pollen_site_sequences.geojson"
        )
        features.extend(json.loads(normalized.read_text())["features"])
    normalized.write_text(
        json.dumps({"type": "FeatureCollection", "features": features})
    )
    _, points, artifacts = _load_landclim_points(tmp_path)
    assert len(points) == 3
    assert {row["path"] for row in artifacts} == {
        "data/landclim/normalized/nordic_pollen_site_sequences.geojson",
        *(f"data/landclim/raw/{filename}" for filename, _ in SOURCES.values()),
    }


def test_missing_selected_workbook_refuses_lineage(tmp_path: Path) -> None:
    filename, locator = SOURCES["900966"]
    _fixture(
        tmp_path,
        dataset="900966",
        path=f"data/landclim/raw/{filename}",
        locator=locator,
        doi="https://doi.org/10.1594/PANGAEA.900966",
    )
    (tmp_path / "data/landclim/raw" / filename).unlink()
    with pytest.raises(ValueError, match="Governed source artifact is missing"):
        _load_landclim_points(tmp_path)


def test_landclim_i_site_refuses_absence_from_selected_lct_workbook(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.collection.sources.boundaries.review.loaders import landclim

    filename, locator = SOURCES["897303"]
    _fixture(
        tmp_path,
        dataset="897303",
        path=f"data/landclim/raw/{filename}",
        locator=locator,
        doi="https://doi.org/10.1594/PANGAEA.897303",
    )
    monkeypatch.setattr(
        landclim, "load_repository_country_boundaries", lambda _root: {}, raising=False
    )
    monkeypatch.setattr(
        landclim, "landclim_i_site_records", lambda *_args: [], raising=False
    )
    with pytest.raises(ValueError, match="LandClim I.*selected.*workbook"):
        _load_landclim_points(tmp_path)


def test_landclim_i_pft_only_site_cannot_be_attributed_to_lct(tmp_path: Path) -> None:
    filename, locator = SOURCES["897303"]
    _fixture(
        tmp_path,
        dataset="897303",
        path=f"data/landclim/raw/{filename}",
        locator=locator,
        doi="https://doi.org/10.1594/PANGAEA.897303",
    )
    raw = tmp_path / "data/landclim/raw"
    lct = raw / filename
    pft = raw / "landclim_i_plant_functional_types.xlsx"
    pft.write_bytes(lct.read_bytes())
    write_xlsx(
        lct,
        {
            "SiteData": [
                [
                    "Country",
                    "Site",
                    "Archive",
                    "Lat",
                    "Lon",
                    "Elevation",
                    "Area",
                    "Basin",
                ],
                ["", "", "", "", "", "", "", ""],
                ["SWE", "Different", "EPD", "59.0", "18.0", "", "", "L"],
            ]
        },
    )
    with pytest.raises(ValueError, match="LandClim I.*selected.*workbook"):
        _load_landclim_points(tmp_path)
