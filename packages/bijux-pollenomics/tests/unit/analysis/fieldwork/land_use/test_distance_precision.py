"""Fieldwork membership uses source coordinate precision, not display rounding."""

from copy import deepcopy
import math
from pathlib import Path
from types import SimpleNamespace

import pytest

from bijux_pollenomics.adna.domain.models import AdnaChronology
from bijux_pollenomics.adna.domain.models.localities import AdnaSampleChronologySupport
from bijux_pollenomics.analysis.fieldwork import land_use
from bijux_pollenomics.analysis.fieldwork.land_use.spatial import within_radius
from bijux_pollenomics.core.geospatial.distance import EARTH_RADIUS_KM, haversine_km


def test_fieldwork_context_uses_unrounded_coordinates_at_radius_boundary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = land_use._Target(
        requested_name="Lake",
        registry_name="Lake",
        latitude=0.0,
        longitude=0.0,
        target_class="registered_lake",
        lake_decision="include_lake_review",
        decision_reason="fixture",
        coordinate_source="synthetic",
    )
    boundary = math.degrees(20.0 / EARTH_RADIUS_KM)
    inside, outside = boundary - 1e-7, boundary + 1e-7
    assert (
        haversine_km(latitude_a=0, longitude_a=0, latitude_b=0, longitude_b=inside) < 20
    )
    assert (
        haversine_km(latitude_a=0, longitude_a=0, latitude_b=0, longitude_b=outside)
        > 20
    )
    assert round(outside, 6) < boundary
    for distance, admitted in ((19.999999, True), (20.0, True), (20.000001, False)):
        assert (
            within_radius(
                target,
                latitude=0.0,
                longitude=0.0,
                distance_km=lambda _distance=distance, **_: _distance,
                context_radius_km=20,
            )
            is admitted
        )

    support = AdnaSampleChronologySupport(
        "animal-1",
        AdnaChronology(
            "sample",
            100,
            200,
            150,
            evidence_class="direct_numeric_sample_date",
            precision_posture="sample_precise_interval",
        ),
    )
    animal = {
        "latitude": 0.0,
        "longitude": outside,
        "coordinate_uncertainty_m": 100.0,
        "sample_count": 1,
        "sample_ids": ["animal-1"],
        "sample_chronologies": [support.as_dict()],
    }
    original = deepcopy(animal)

    def count(row):
        return land_use._overlapping_animal_context(
            target=target, localities=[row], time_start_bp=0, time_end_bp=300
        )

    assert count(animal) == {"locality_count": 0, "sample_count": 0}
    assert count({**animal, "longitude": inside}) == {
        "locality_count": 1,
        "sample_count": 1,
    }
    assert count(
        {**animal, "longitude": inside, "coordinate_uncertainty_m": 1000.0}
    ) == {"locality_count": 1, "sample_count": 1}
    for bad in (None, "0", True, float("nan"), float("inf"), 181.0):
        assert count({**animal, "longitude": bad}) == {
            "locality_count": 0,
            "sample_count": 0,
        }
    assert animal == original
    feature_point = {
        "geometry": {"type": "Point", "coordinates": [inside, 0.0]},
        "properties": {
            "time_start_bp": 100,
            "time_end_bp": 200,
            "source_url": "fixture",
            "source": "SEAD",
            "layer_key": "sead-temporal-evidence",
            "temporal_semantics": {
                "comparability_posture": "numeric_interval",
                "time_start_bp": 100,
                "time_end_bp": 200,
            },
        },
    }

    def geo_count(point):
        return land_use._overlapping_geojson_context(
            target=target, features=[point], time_start_bp=0, time_end_bp=300
        )["record_count"]

    assert geo_count(feature_point) == 1
    for coordinate in (outside, "0", True, float("nan")):
        changed = deepcopy(feature_point)
        changed["geometry"]["coordinates"][0] = coordinate
        assert geo_count(changed) == 0

    # The real public synthesis uses the same animal consumer; unrelated source
    # acquisition is replaced with a single controlled no-pollen feature.
    feature = {
        "properties": {
            "dataset_id": "937075",
            "parent_grid_record_id": "synthetic-grid-cell",
            "time_start_bp": 0,
            "time_end_bp": 300,
            "quality_class": "no_pollen_data",
        }
    }
    monkeypatch.setattr(land_use, "_load_features", lambda path: [])
    monkeypatch.setattr(land_use, "_synthesis_targets", lambda report: (target,))
    monkeypatch.setattr(land_use, "_target_landclim_features", lambda *args: [feature])
    monkeypatch.setattr(
        land_use,
        "_target_row",
        lambda *args, **kwargs: {
            "requested_name": "Lake",
            "landclim_coverage_posture": "covered_by_governed_grid",
        },
    )

    def synthesize(row):
        return land_use.build_sweden_land_use_synthesis(
            context_root=tmp_path,
            lake_report=SimpleNamespace(assessments=()),
            human_localities=[],
            animal_localities=[row],
        )

    assert synthesize(animal)["rows"][0]["animal_adna_sample_count_20km"] == 0
    assert (
        synthesize({**animal, "longitude": inside})["rows"][0][
            "animal_adna_sample_count_20km"
        ]
        == 1
    )
