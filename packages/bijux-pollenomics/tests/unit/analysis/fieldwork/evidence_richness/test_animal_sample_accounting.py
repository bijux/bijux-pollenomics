"""Invalid animal sample ownership cannot contribute fallback counts."""

import json
from pathlib import Path

import pytest

from bijux_pollenomics.analysis import build_sweden_lake_evidence_richness_report
from bijux_pollenomics.analysis.fieldwork.evidence_richness.temporal import (
    _extract_animal_points,
)

from .test_report.support import _locality, _svar_polygon_feature


@pytest.mark.parametrize("ids,count", [(["a", "b", "c"], 2), (["a", "a"], 2)])
def test_invalid_owned_animals_do_not_become_undated_fallback(
    ids: list[str], count: int
) -> None:
    row = {
        "site_record_id": "invalid",
        "latitude": 59.0,
        "longitude": 18.0,
        "sample_ids": ids,
        "sample_count": count,
    }
    with pytest.raises(ValueError, match="ownership"):
        _extract_animal_points([row])


def test_dated_subset_retains_owned_and_undated_counts() -> None:
    source = _locality("Source", 59.0, 18.0, sample_count=2)
    row = {
        "site_record_id": "owned",
        "latitude": 59.0,
        "longitude": 18.0,
        "sample_count": 2,
        "sample_ids": ["S0", "S1"],
        "sample_chronologies": [source.sample_chronologies[0].as_dict()],
    }
    dated, undated = _extract_animal_points([row])
    assert dated.sample_count == undated.sample_count == 1
    assert dated.time_start_bp == 2500 and dated.time_end_bp == 3500
    assert undated.time_start_bp is None and undated.time_end_bp is None


def test_foreign_chronology_cannot_enter_fallback() -> None:
    source = _locality("Source", 59.0, 18.0, sample_count=1)
    row = {
        "site_record_id": "invalid",
        "latitude": 59.0,
        "longitude": 18.0,
        "sample_count": 1,
        "sample_ids": ["different"],
        "sample_chronologies": [source.sample_chronologies[0].as_dict()],
    }
    with pytest.raises(ValueError, match="ownership"):
        _extract_animal_points([row])


def test_duplicate_chronology_cannot_enter_fallback() -> None:
    source = _locality("Source", 59.0, 18.0, sample_count=1)
    support = source.sample_chronologies[0].as_dict()
    row = {
        "site_record_id": "invalid",
        "latitude": 59.0,
        "longitude": 18.0,
        "sample_count": 1,
        "sample_ids": ["S0"],
        "sample_chronologies": [support, support],
    }
    with pytest.raises(ValueError, match="ownership"):
        _extract_animal_points([row])


def test_report_records_invalid_animal_ownership_and_counts_valid_neighbor(
    tmp_path: Path,
) -> None:
    path = tmp_path / "neotoma/normalized/nordic_pollen_sites.geojson"
    path.parent.mkdir(parents=True)
    path.write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "geometry": {"type": "Point", "coordinates": [18.0, 59.0]},
                        "properties": {
                            "country": "Sweden",
                            "name": "Lake One",
                            "description": "Lake basin",
                            "layer_key": "neotoma-pollen",
                            "record_id": "lake-1",
                        },
                    }
                ],
            }
        )
    )
    svar = tmp_path / "svar/normalized/sweden_lake_registry.geojson"
    svar.parent.mkdir(parents=True)
    svar.write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    _svar_polygon_feature(
                        record_id="1001",
                        name="Lake One",
                        latitude=59.0,
                        longitude=18.0,
                        area_km2=1.0,
                    )
                ],
            }
        )
    )
    invalid = {
        "site_record_id": "invalid",
        "latitude": 59.0,
        "longitude": 18.0,
        "sample_ids": ["a", "b", "c"],
        "sample_count": 2,
    }
    valid = {
        "site_record_id": "valid",
        "latitude": 59.0,
        "longitude": 18.0,
        "sample_count": 3,
    }
    report = build_sweden_lake_evidence_richness_report(
        context_root=tmp_path,
        human_localities=(_locality("Lake One", 59.0, 18.0, sample_count=2),),
        animal_localities=(invalid, valid),
        radii_km=(10,),
    )
    assert report.methodology["candidate_source"] == "svar_lake_registry"
    assert report.assessments[0].band_scores[0].domesticated_animal_sample_count == 3
    assert (
        report.methodology["animal_sample_ownership_refusals"][0]["source_record"]
        == "invalid"
    )
    saved = json.loads(json.dumps(report.as_dict()))
    assert (
        saved["methodology"]["animal_sample_ownership_refusals"][0]["reason"]
        == "invalid_sample_ownership"
    )
