from __future__ import annotations

import csv
import json
from pathlib import Path
import tempfile

from bijux_pollenomics.analysis import (
    build_lake_archaeology_sensitivity_payload,
    build_sweden_lake_evidence_richness_report,
    write_lake_evidence_richness_geojson,
    write_lake_evidence_richness_registry_csv,
)
from bijux_pollenomics.collection.sources.raa import assess_raa_density_authority
from tests.unit.analysis.fieldwork.payload_views import require_mapping, require_string

from .support import (
    _admit_raa_density_fixture,
    _locality,
    _point_feature,
    _raa_feature,
    _svar_polygon_feature,
    _write_json,
)


def test_build_sweden_lake_evidence_richness_report_ranks_multi_signal_lakes() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        _write_json(
            root / "neotoma" / "normalized" / "nordic_pollen_sites.geojson",
            {
                "type": "FeatureCollection",
                "features": [
                    _point_feature(
                        source="Neotoma",
                        layer_key="neotoma-pollen",
                        layer_label="Neotoma pollen sites",
                        category="Pollen",
                        country="Sweden",
                        record_id="n1",
                        name="Lake Alpha",
                        latitude=57.0,
                        longitude=14.0,
                        description="Lake basin with deep sequence.",
                    ),
                    _point_feature(
                        source="Neotoma",
                        layer_key="neotoma-pollen",
                        layer_label="Neotoma pollen sites",
                        category="Pollen",
                        country="Sweden",
                        record_id="n2",
                        name="Lake Gamma",
                        latitude=60.0,
                        longitude=16.0,
                        description="Small lake in upland valley.",
                    ),
                    _point_feature(
                        source="Neotoma",
                        layer_key="neotoma-pollen",
                        layer_label="Neotoma pollen sites",
                        category="Pollen",
                        country="Sweden",
                        record_id="n3",
                        name="Bog Beta",
                        latitude=58.0,
                        longitude=15.0,
                        description="Raised bog with peat accumulation.",
                    ),
                ],
            },
        )
        _write_json(
            root / "landclim" / "normalized" / "nordic_pollen_site_sequences.geojson",
            {
                "type": "FeatureCollection",
                "features": [
                    _point_feature(
                        source="LandClim",
                        layer_key="landclim-sites",
                        layer_label="LandClim pollen sites",
                        category="Pollen sequence",
                        country="Sweden",
                        record_id="l1",
                        name="Lake Alpha",
                        latitude=57.0005,
                        longitude=14.0005,
                        description="LandClim site metadata.",
                    ),
                    _point_feature(
                        source="LandClim",
                        layer_key="landclim-sites",
                        layer_label="LandClim pollen sites",
                        category="Pollen sequence",
                        country="Sweden",
                        record_id="l2",
                        name="Lake Gamma",
                        latitude=60.0,
                        longitude=16.0,
                        description="LandClim site metadata.",
                    ),
                ],
            },
        )
        _write_json(
            root / "sead" / "normalized" / "nordic_environmental_sites.geojson",
            {
                "type": "FeatureCollection",
                "features": [
                    _point_feature(
                        source="SEAD",
                        layer_key="sead-sites",
                        layer_label="SEAD sites",
                        category="Environmental archaeology",
                        country="Sweden",
                        record_id="s1",
                        name="Alpha archaeology 1",
                        latitude=57.03,
                        longitude=14.01,
                        description="Nearby archaeology.",
                    ),
                    _point_feature(
                        source="SEAD",
                        layer_key="sead-sites",
                        layer_label="SEAD sites",
                        category="Environmental archaeology",
                        country="Sweden",
                        record_id="s2",
                        name="Alpha archaeology 2",
                        latitude=57.04,
                        longitude=14.02,
                        description="Nearby archaeology.",
                    ),
                    _point_feature(
                        source="SEAD",
                        layer_key="sead-sites",
                        layer_label="SEAD sites",
                        category="Environmental archaeology",
                        country="Sweden",
                        record_id="s3",
                        name="Gamma archaeology",
                        latitude=60.12,
                        longitude=16.08,
                        description="More distant archaeology.",
                    ),
                ],
            },
        )
        _write_json(
            root / "raa" / "normalized" / "sweden_archaeology_density.geojson",
            {
                "type": "FeatureCollection",
                "features": [
                    _raa_feature(
                        min_longitude=13.5,
                        min_latitude=56.5,
                        max_longitude=14.5,
                        max_latitude=57.5,
                        count=12,
                    ),
                    _raa_feature(
                        min_longitude=15.5,
                        min_latitude=59.5,
                        max_longitude=16.5,
                        max_latitude=60.5,
                        count=3,
                    ),
                ],
            },
        )
        refused_report = build_sweden_lake_evidence_richness_report(
            context_root=root,
            human_localities=(
                _locality("Alpha human cluster", 57.02, 14.02, sample_count=8),
                _locality("Gamma human cluster", 60.12, 16.04, sample_count=2),
            ),
            animal_localities=(
                {
                    "locality": "Alpha horse",
                    "latitude": 57.05,
                    "longitude": 14.04,
                    "sample_count": 1,
                },
            ),
        )
        assert (
            require_mapping(refused_report.methodology["raa_density_authority"])[
                "admitted"
            ]
            is False
        )
        reason_codes = require_mapping(
            refused_report.methodology["raa_density_authority"]
        )["reason_codes"]
        assert isinstance(reason_codes, list)
        assert "missing_density_membership" in reason_codes
        assert "RAÄ density is excluded" in require_string(
            refused_report.methodology["archaeology_note"]
        )
        assert all(
            score.raa_density_site_count is None
            for assessment in refused_report.assessments
            for score in assessment.band_scores
        )
        assert refused_report.assessments[0].band_scores[0].archaeology_signal > 0

        _admit_raa_density_fixture(root, heritage_site_count=15)
        assert assess_raa_density_authority(root).admitted
        report = build_sweden_lake_evidence_richness_report(
            context_root=root,
            human_localities=(
                _locality("Alpha human cluster", 57.02, 14.02, sample_count=8),
                _locality("Gamma human cluster", 60.12, 16.04, sample_count=2),
            ),
            animal_localities=(
                {
                    "locality": "Alpha horse",
                    "latitude": 57.05,
                    "longitude": 14.04,
                    "sample_count": 1,
                },
            ),
        )

        assert report.schema_version == "sweden-lake-evidence-richness.v3"
        assert report.candidate_count == 2
        assert [
            assessment.candidate.lake_name for assessment in report.assessments
        ] == [
            "Alpha",
            "Gamma",
        ]
        top = report.assessments[0]
        assert top.candidate.direct_pollen_source_count == 2
        assert top.aggregate_score > report.assessments[1].aggregate_score
        assert top.band_scores[0].human_adna_locality_count == 1
        assert top.band_scores[0].domesticated_animal_locality_count == 1
        assert top.band_scores[0].sead_site_count == 2
        assert top.band_scores[0].raa_density_site_count == 12
        assert top.band_scores[0].as_dict()["raa_density_site_count"] == 12
        assert report.methodology["raa_density_authority"] == {
            "admitted": True,
            "reason_codes": [],
            "archived_feature_count": 15,
            "heritage_site_count": 15,
            "density_site_count": 15,
            "density_feature_count": 2,
            "reviewer_id": "test-reviewer",
        }
        assert "RAÄ contributes coarse" in require_string(
            report.methodology["archaeology_note"]
        )
        assert top.candidate.lake_label == "Alpha"
        assert top.candidate.ambiguity_flags == ()
        assert (
            top.candidate.coordinate_resolution_method
            == "modal_source_coordinate_with_distance_tiebreak"
        )
        assert top.candidate.latitude == 57.0005
        assert top.candidate.longitude == 14.0005
        assert top.candidate.representative_source_record == "landclim-sites:l1"
        sensitivity = build_lake_archaeology_sensitivity_payload(report)
        assert "RAÄ density alone" in sensitivity["methodology"]["decision_rule"]
        assert (
            "coarse RAÄ density 0.20"
            in sensitivity["methodology"]["archaeology_signal_contract"]
        )
        alpha_baseline = next(
            row
            for row in sensitivity["rows"]
            if row["profile_key"] == "baseline" and row["lake_label"] == "Alpha"
        )
        assert alpha_baseline["sead_temporal_context_window_count"] == 0
        assert alpha_baseline["sead_temporal_context_record_count"] == 0
        assert alpha_baseline["temporal_context_windows"] == "late_holocene"


def test_build_sweden_lake_evidence_richness_report_prefers_svar_lakes() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _write_json(
            root / "svar" / "normalized" / "sweden_lake_registry.geojson",
            {
                "type": "FeatureCollection",
                "features": [
                    _svar_polygon_feature(
                        record_id="1001",
                        name="Lake Alpha",
                        latitude=57.0,
                        longitude=14.0,
                        area_km2=2.3,
                    ),
                    _svar_polygon_feature(
                        record_id="1002",
                        name="Lake Gamma",
                        latitude=60.0,
                        longitude=16.0,
                        area_km2=1.1,
                    ),
                    _svar_polygon_feature(
                        record_id="1003",
                        name="Lake Delta",
                        latitude=63.0,
                        longitude=19.0,
                        area_km2=0.8,
                    ),
                ],
            },
        )
        _write_json(
            root / "neotoma" / "normalized" / "nordic_pollen_sites.geojson",
            {
                "type": "FeatureCollection",
                "features": [
                    _point_feature(
                        source="Neotoma",
                        layer_key="neotoma-pollen",
                        layer_label="Neotoma pollen sites",
                        category="Pollen",
                        country="Sweden",
                        record_id="n1",
                        name="Lake Alpha",
                        latitude=57.0005,
                        longitude=14.0005,
                        description="Lake basin with deep sequence.",
                    ),
                    _point_feature(
                        source="Neotoma",
                        layer_key="neotoma-pollen",
                        layer_label="Neotoma pollen sites",
                        category="Pollen",
                        country="Sweden",
                        record_id="n2",
                        name="Lake Gamma",
                        latitude=60.0005,
                        longitude=16.0004,
                        description="Lake basin with chronology.",
                    ),
                    _point_feature(
                        source="Neotoma",
                        layer_key="neotoma-pollen",
                        layer_label="Neotoma pollen sites",
                        category="Pollen",
                        country="Sweden",
                        record_id="n3",
                        name="Lake Delta",
                        latitude=63.0003,
                        longitude=19.0002,
                        description="Lake basin with chronology.",
                    ),
                ],
            },
        )
        _write_json(
            root / "landclim" / "normalized" / "nordic_pollen_site_sequences.geojson",
            {"type": "FeatureCollection", "features": []},
        )
        _write_json(
            root / "sead" / "normalized" / "nordic_environmental_sites.geojson",
            {
                "type": "FeatureCollection",
                "features": [
                    _point_feature(
                        source="SEAD",
                        layer_key="sead-sites",
                        layer_label="SEAD sites",
                        category="Environmental archaeology",
                        country="Sweden",
                        record_id="s1",
                        name="Alpha archaeology",
                        latitude=57.03,
                        longitude=14.01,
                        description="Nearby archaeology.",
                    ),
                    _point_feature(
                        source="SEAD",
                        layer_key="sead-sites",
                        layer_label="SEAD sites",
                        category="Environmental archaeology",
                        country="Sweden",
                        record_id="s2",
                        name="Gamma archaeology",
                        latitude=60.12,
                        longitude=16.08,
                        description="More distant archaeology.",
                    ),
                ],
            },
        )
        _write_json(
            root / "raa" / "normalized" / "sweden_archaeology_density.geojson",
            {
                "type": "FeatureCollection",
                "features": [
                    _raa_feature(
                        min_longitude=13.5,
                        min_latitude=56.5,
                        max_longitude=14.5,
                        max_latitude=57.5,
                        count=1200,
                    ),
                    _raa_feature(
                        min_longitude=15.5,
                        min_latitude=59.5,
                        max_longitude=16.5,
                        max_latitude=60.5,
                        count=300,
                    ),
                ],
            },
        )

        report = build_sweden_lake_evidence_richness_report(
            context_root=root,
            human_localities=(
                _locality("Alpha human cluster", 57.02, 14.02, sample_count=8),
                _locality("Gamma human cluster", 60.12, 16.04, sample_count=2),
            ),
            animal_localities=(
                {
                    "locality": "Alpha horse",
                    "latitude": 57.05,
                    "longitude": 14.04,
                    "sample_count": 1,
                },
            ),
        )

        assert report.candidate_count == 2
        assert [
            assessment.candidate.lake_name for assessment in report.assessments
        ] == [
            "Alpha",
            "Gamma",
        ]
        top = report.assessments[0]
        assert top.candidate.representative_source_record == "svar-lakes:1001"
        assert (
            top.candidate.coordinate_resolution_method
            == "svar_polygon_representative_point"
        )
        assert abs(top.candidate.latitude - 57.0) < 1e-6
        assert abs(top.candidate.longitude - 14.0) < 1e-6
        assert top.candidate.lake_registry_id == "1001"
        assert top.candidate.lake_registry_uuid == "uuid-1001"
        assert top.candidate.lake_water_identity == "water-1001"
        assert top.candidate.lake_name_status == "official_register_name"
        assert top.candidate.lake_area_km2 == 2.3
        assert top.candidate.lake_sampling_posture == "sampling_lake_candidate"
        assert top.candidate.lake_sampling_fit == 1.0
        assert top.aggregate_score > report.assessments[1].aggregate_score
        assert (
            require_mapping(report.methodology["score_components"])["human_adna_signal"]
            == 0.59
        )
        assert "ranking_decision_rule" in report.methodology
        narrow = build_sweden_lake_evidence_richness_report(
            context_root=root,
            human_localities=(
                _locality("Alpha human cluster", 57.02, 14.02, sample_count=8),
            ),
            animal_localities=(),
            radii_km=(10, 30),
        )
        narrow_result = build_lake_archaeology_sensitivity_payload(narrow)
        assert narrow_result["radius_weights"] == {10: 0.35, 30: 0.18}
        narrow_baseline = next(
            row for row in narrow_result["rows"] if row["profile_key"] == "baseline"
        )
        assert (
            narrow_baseline["aggregate_score"] == narrow.assessments[0].aggregate_score
        )
        assert narrow_baseline["archaeology_signal_20km"] is None
        sensitivity = build_lake_archaeology_sensitivity_payload(report)
        assert sensitivity["candidate_source"] == "svar_lake_registry"
        assert [
            profile["archaeology_weight"] for profile in sensitivity["profiles"]
        ] == [0.03, 0.07, 0.15]
        baseline = {
            row["lake_token"]: row
            for row in sensitivity["rows"]
            if row["profile_key"] == "baseline"
        }
        for assessment in report.assessments:
            row = baseline[assessment.candidate.lake_token]
            assert row["aggregate_score"] == assessment.aggregate_score
            assert [band["total_score"] for band in row["band_scores"]] == [
                band.total_score for band in assessment.band_scores
            ]
        candidate, band = top.candidate, top.band_scores[0]
        blended = 0.65 * candidate.direct_pollen_signal + 0.35 * min(
            1.0, candidate.direct_pollen_source_count / 2
        )
        expected = (
            0.59 * band.human_signal
            + 0.14 * blended
            + 0.07 * band.nearby_pollen_signal
            + 0.07 * band.archaeology_signal
            + 0.04 * band.animal_signal
            + 0.02 * band.diversity_signal
            + 0.07 * candidate.lake_sampling_fit
        )
        assert blended != candidate.direct_pollen_signal
        assert band.total_score == round(expected, 4)

        registry_csv_path = root / "sweden_lake_evidence_registry.csv"
        geojson_path = root / "sweden_lake_evidence.geojson"
        write_lake_evidence_richness_registry_csv(registry_csv_path, report)
        write_lake_evidence_richness_geojson(geojson_path, report)

        with registry_csv_path.open(encoding="utf-8", newline="") as handle:
            registry_rows = list(csv.DictReader(handle))
        geojson = json.loads(geojson_path.read_text(encoding="utf-8"))

        assert registry_rows[0]["lake_registry_id"] == "1001"
        assert registry_rows[0]["lake_name_status"] == "official_register_name"
        assert registry_rows[0]["lake_sampling_posture"] == "sampling_lake_candidate"
        assert registry_rows[0]["lake_sampling_fit"] == "1.0"
        popup_rows = {
            row["label"]: row["value"]
            for row in geojson["features"][0]["properties"]["popup_rows"]
        }
        assert popup_rows["Lake registry id"] == "1001"
        assert popup_rows["Lake name status"] == "official_register_name"
        assert popup_rows["Sampling posture"] == "sampling_lake_candidate"
