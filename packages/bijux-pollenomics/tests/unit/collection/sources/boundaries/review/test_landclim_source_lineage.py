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
        raw / SOURCES["900966"][0],
        {
            "Metadata": [
                [
                    "Grid",
                    "Site Name",
                    "Source",
                    "Lat.",
                    "Long.",
                    "Elevation",
                    "Area",
                    "Basin",
                ],
                ["GC-1", "Example", "EPD", "59.0", "18.0", "1", "1", "Lake"],
            ]
        },
    )
    write_xlsx(
        raw / SOURCES["937075"][0],
        {
            "LANDCLIMII metadata file": [
                ["csvfilename", "SiteName", "latdd", "londd", "Country", "nTWs"],
                ["sequence", "Example", "59.0", "18.0", "Sweden", "1"],
            ]
        },
    )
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
        else "GC1:Example"
    )
    record = {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [18, 59]},
        "properties": {
            "record_id": f"{dataset}:{identity}",
            "name": "Example",
            "country": "Sweden",
            "source_url": doi,
            "popup_rows": (
                [{"label": "Reported country", "value": "SWE"}]
                if dataset == "897303"
                else [{"label": "Reported country", "value": "Sweden"}]
                if dataset == "937075"
                else []
            ),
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
    assert (
        points[0].raw_country
        == {"900966": None, "897303": "SWE", "937075": "Sweden"}[dataset]
    )
    assert points[0].lineage[1] == {
        "path": path,
        "locator": f"{locator.split(':', 1)[0]}[derived_record_id={json.dumps(points[0].source_record_id.removeprefix('landclim:site-sequence:'), ensure_ascii=False)}]",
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
    with pytest.raises(ValueError, match="LandClim source workbook is invalid"):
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
        landclim, "landclim_i_site_records", lambda *_args, **_kwargs: [], raising=False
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
    with pytest.raises(
        ValueError, match="LandClim source identity is missing or ambiguous"
    ):
        _load_landclim_points(tmp_path)


@pytest.mark.parametrize("dataset", ["900966", "937075"])
@pytest.mark.parametrize(
    "fault",
    [
        "forged_id",
        "wrong_name",
        "wrong_country",
        "wrong_coordinates",
        "invalid_workbook",
        "duplicate_source",
    ],
)
def test_native_source_rows_must_match_unambiguously(
    tmp_path: Path, dataset: str, fault: str
) -> None:
    filename, locator = SOURCES[dataset]
    _fixture(
        tmp_path,
        dataset=dataset,
        path=f"data/landclim/raw/{filename}",
        locator=locator,
        doi=f"https://doi.org/10.1594/PANGAEA.{dataset}",
    )
    path = tmp_path / "data/landclim/normalized/nordic_pollen_site_sequences.geojson"
    payload = json.loads(path.read_text())
    feature = payload["features"][0]
    properties = feature["properties"]
    if fault == "forged_id":
        if dataset == "900966":
            properties["record_id"] = "900966:GC9:Example"
        else:
            properties["record_id"] = "937075:other"
            properties["temporal_semantics"]["provenance_locator"] = (
                "LANDCLIMII metadata file:other"
            )
    elif fault == "wrong_name":
        properties["name"] = "Different"
    elif fault == "wrong_country":
        properties["country"] = "Norway"
    elif fault == "wrong_coordinates":
        feature["geometry"]["coordinates"] = [18.1, 59]
    elif fault == "invalid_workbook":
        (tmp_path / "data/landclim/raw" / filename).write_bytes(b"not an xlsx")
    else:
        sheet = "Metadata" if dataset == "900966" else "LANDCLIMII metadata file"
        if dataset == "900966":
            header = [
                "Grid",
                "Site Name",
                "Source",
                "Lat.",
                "Long.",
                "Elevation",
                "Area",
                "Basin",
            ]
            row = ["GC-1", "Example", "EPD", "59.0", "18.0", "1", "1", "Lake"]
        else:
            header = ["csvfilename", "SiteName", "latdd", "londd", "Country", "nTWs"]
            row = ["sequence", "Example", "59.0", "18.0", "Sweden", "1"]
        write_xlsx(
            tmp_path / "data/landclim/raw" / filename, {sheet: [header, row, row]}
        )
    path.write_text(json.dumps(payload))
    with pytest.raises((ValueError, KeyError), match="LandClim|xlsx|workbook|ZIP"):
        _load_landclim_points(tmp_path)


def test_lct_locator_includes_unambiguous_derived_site_identity(tmp_path: Path) -> None:
    filename, locator = SOURCES["897303"]
    _fixture(
        tmp_path,
        dataset="897303",
        path=f"data/landclim/raw/{filename}",
        locator=locator,
        doi="https://doi.org/10.1594/PANGAEA.897303",
    )
    _, points, _ = _load_landclim_points(tmp_path)
    assert (
        points[0].lineage[1]["locator"]
        == 'SiteData[derived_record_id="897303:Example:59.000000:18.000000"]'
    )


def test_same_name_lct_sites_keep_distinct_coordinate_qualified_locators(
    tmp_path: Path,
) -> None:
    filename, locator = SOURCES["897303"]
    _fixture(
        tmp_path,
        dataset="897303",
        path=f"data/landclim/raw/{filename}",
        locator=locator,
        doi="https://doi.org/10.1594/PANGAEA.897303",
    )
    path = tmp_path / "data/landclim/normalized/nordic_pollen_site_sequences.geojson"
    normalized = json.loads(path.read_text())
    original = normalized["features"][0]
    second = json.loads(json.dumps(original))
    second["properties"]["record_id"] = "897303:Example:59.100000:18.100000"
    second["geometry"]["coordinates"] = [18.1, 59.1]
    normalized["features"].append(second)
    path.write_text(json.dumps(normalized))
    write_xlsx(
        tmp_path / "data/landclim/raw" / filename,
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
                ["SWE", "Example", "EPD", "59.1", "18.1", "", "", "L"],
            ]
        },
    )
    _, points, _ = _load_landclim_points(tmp_path)
    assert [point.lineage[1]["locator"] for point in points] == [
        'SiteData[derived_record_id="897303:Example:59.000000:18.000000"]',
        'SiteData[derived_record_id="897303:Example:59.100000:18.100000"]',
    ]


def test_workbook_change_after_source_read_refuses_lineage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.collection.sources.boundaries.review.loaders import landclim

    filename, locator = SOURCES["900966"]
    _fixture(
        tmp_path,
        dataset="900966",
        path=f"data/landclim/raw/{filename}",
        locator=locator,
        doi="https://doi.org/10.1594/PANGAEA.900966",
    )
    original = landclim.marquer_site_records

    def changing_reader(path: Path, *args: object) -> object:
        result = original(path, *args)
        path.write_bytes(b"different bytes")
        return result

    monkeypatch.setattr(landclim, "marquer_site_records", changing_reader)
    with pytest.raises(ValueError, match="LandClim.*changed"):
        _load_landclim_points(tmp_path)


@pytest.mark.parametrize("dataset", ["900966", "897303", "937075"])
def test_source_id_duplicate_outside_selected_geography_is_refused(
    tmp_path: Path, dataset: str
) -> None:
    filename, locator = SOURCES[dataset]
    _fixture(
        tmp_path,
        dataset=dataset,
        path=f"data/landclim/raw/{filename}",
        locator=locator,
        doi=f"https://doi.org/10.1594/PANGAEA.{dataset}",
    )
    workbook = tmp_path / "data/landclim/raw" / filename
    if dataset == "900966":
        header = [
            "Grid",
            "Site Name",
            "Source",
            "Lat.",
            "Long.",
            "Elevation",
            "Area",
            "Basin",
        ]
        rows = [
            ["GC-1", "Example", "EPD", "59.0", "18.0", "1", "1", "Lake"],
            ["GC-1", "Example", "EPD", "80.0", "18.0", "1", "1", "Lake"],
        ]
        sheet = "Metadata"
    elif dataset == "937075":
        header = ["csvfilename", "SiteName", "latdd", "londd", "Country", "nTWs"]
        rows = [
            ["sequence", "Example", "59.0", "18.0", "Sweden", "1"],
            ["sequence", "Example", "80.0", "18.0", "Sweden", "1"],
        ]
        sheet = "LANDCLIMII metadata file"
    else:
        normalized = (
            tmp_path / "data/landclim/normalized/nordic_pollen_site_sequences.geojson"
        )
        payload = json.loads(normalized.read_text())
        payload["features"][0]["properties"]["record_id"] = (
            "897303:Example:60.800000:18.000000"
        )
        payload["features"][0]["geometry"]["coordinates"] = [18.0, 60.8]
        normalized.write_text(json.dumps(payload))
        header = [
            "Country",
            "Site",
            "Archive",
            "Lat",
            "Lon",
            "Elevation",
            "Area",
            "Basin",
        ]
        rows = [
            ["", "", "", "", "", "", "", ""],
            ["SWE", "Example", "EPD", "60.8", "18.0", "", "", "L"],
            ["unknown", "Example", "EPD", "60.8", "18.0", "", "", "L"],
        ]
        sheet = "SiteData"
    write_xlsx(workbook, {sheet: [header, *rows]})
    with pytest.raises(ValueError, match="LandClim.*(ambiguous|exactly one)"):
        _load_landclim_points(tmp_path)


def test_lct_locator_uses_actual_supported_site_data_sheet(tmp_path: Path) -> None:
    filename, locator = SOURCES["897303"]
    _fixture(
        tmp_path,
        dataset="897303",
        path=f"data/landclim/raw/{filename}",
        locator=locator,
        doi="https://doi.org/10.1594/PANGAEA.897303",
    )
    write_xlsx(
        tmp_path / "data/landclim/raw" / filename,
        {
            "Site Data": [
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
    _, points, _ = _load_landclim_points(tmp_path)
    assert (
        points[0].lineage[1]["locator"]
        == 'Site Data[derived_record_id="897303:Example:59.000000:18.000000"]'
    )


def test_lct_sheet_selection_matches_producer_preference(tmp_path: Path) -> None:
    filename, locator = SOURCES["897303"]
    _fixture(
        tmp_path,
        dataset="897303",
        path=f"data/landclim/raw/{filename}",
        locator=locator,
        doi="https://doi.org/10.1594/PANGAEA.897303",
    )
    header = ["Country", "Site", "Archive", "Lat", "Lon", "Elevation", "Area", "Basin"]
    blank = ["", "", "", "", "", "", "", ""]
    example = ["SWE", "Example", "EPD", "59.0", "18.0", "", "", "L"]
    different = ["SWE", "Different", "EPD", "59.0", "18.0", "", "", "L"]
    write_xlsx(
        tmp_path / "data/landclim/raw" / filename,
        {"SiteData": [header, blank, example], "Site Data": [header, blank, different]},
    )
    _, points, _ = _load_landclim_points(tmp_path)
    assert (
        points[0].lineage[1]["locator"]
        == 'SiteData[derived_record_id="897303:Example:59.000000:18.000000"]'
    )


@pytest.mark.parametrize("dataset", sorted(SOURCES))
def test_reported_country_must_match_source_row(tmp_path: Path, dataset: str) -> None:
    filename, locator = SOURCES[dataset]
    _fixture(
        tmp_path,
        dataset=dataset,
        path=f"data/landclim/raw/{filename}",
        locator=locator,
        doi=f"https://doi.org/10.1594/PANGAEA.{dataset}",
    )
    path = tmp_path / "data/landclim/normalized/nordic_pollen_site_sequences.geojson"
    normalized = json.loads(path.read_text())
    normalized["features"][0]["properties"]["popup_rows"] = [
        {"label": "Reported country", "value": "Norway"}
    ]
    path.write_text(json.dumps(normalized))
    with pytest.raises(ValueError, match="LandClim.*reported country"):
        _load_landclim_points(tmp_path)


@pytest.mark.parametrize("dataset", ["897303", "937075"])
@pytest.mark.parametrize("fault", ["missing", "duplicate"])
def test_reported_country_omission_or_duplicate_is_refused(
    tmp_path: Path, dataset: str, fault: str
) -> None:
    filename, locator = SOURCES[dataset]
    _fixture(
        tmp_path,
        dataset=dataset,
        path=f"data/landclim/raw/{filename}",
        locator=locator,
        doi=f"https://doi.org/10.1594/PANGAEA.{dataset}",
    )
    path = tmp_path / "data/landclim/normalized/nordic_pollen_site_sequences.geojson"
    normalized = json.loads(path.read_text())
    rows = normalized["features"][0]["properties"]["popup_rows"]
    if fault == "missing":
        rows.clear()
    else:
        rows.append(dict(rows[0]))
    path.write_text(json.dumps(normalized))
    with pytest.raises(ValueError, match="LandClim.*reported country"):
        _load_landclim_points(tmp_path)


def test_source_reported_country_remains_distinct_from_boundary_country(
    tmp_path: Path,
) -> None:
    filename, locator = SOURCES["897303"]
    _fixture(
        tmp_path,
        dataset="897303",
        path=f"data/landclim/raw/{filename}",
        locator=locator,
        doi="https://doi.org/10.1594/PANGAEA.897303",
    )
    workbook = tmp_path / "data/landclim/raw" / filename
    write_xlsx(
        workbook,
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
                ["Norway", "Example", "EPD", "59.0", "18.0", "", "", "L"],
            ]
        },
    )
    path = tmp_path / "data/landclim/normalized/nordic_pollen_site_sequences.geojson"
    normalized = json.loads(path.read_text())
    normalized["features"][0]["properties"]["popup_rows"][0]["value"] = "Norway"
    path.write_text(json.dumps(normalized))
    _, points, _ = _load_landclim_points(tmp_path)
    assert points[0].raw_country == "Norway"
    assert points[0].published_country == "Sweden"
