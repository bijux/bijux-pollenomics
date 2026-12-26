from __future__ import annotations

from pathlib import Path
import tempfile

import pytest

from bijux_pollenomics.analysis import (
    build_sweden_lake_evidence_richness_report,
    render_lake_evidence_richness_markdown,
)
from bijux_pollenomics.collection.catalog.spatiotemporal import (
    build_source_spatiotemporal_posture_payload,
)

from .support import (
    _locality,
    _point_feature,
    _svar_polygon_feature,
    _write_json,
)


def test_lake_evidence_refuses_orphaned_svar_review_subset() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _write_json(
            root / "svar" / "review" / "sweden_lake_candidate_registry.geojson",
            {
                "type": "FeatureCollection",
                "features": [
                    _svar_polygon_feature(
                        record_id="orphan-1001",
                        name="Lake Orphan",
                        latitude=57.0,
                        longitude=14.0,
                        area_km2=2.3,
                    )
                ],
            },
        )

        report = build_sweden_lake_evidence_richness_report(
            context_root=root,
            human_localities=(),
            animal_localities=(),
        )
        markdown = render_lake_evidence_richness_markdown(report)

        assert report.candidate_count == 0
        assert report.assessments == ()
        assert report.methodology["availability_status"] == "blocked"
        assert report.methodology["refusal_reason"] == "governing_svar_registry_missing"
        assert report.methodology["derived_subset_admitted"] is False
        assert "contains `0` admitted candidates" in markdown
        assert "`governing_svar_registry_missing`" in markdown
        assert "No derived review subset is promoted" in markdown


def test_malformed_svar_registry_is_refused_in_posture_and_lake_ranking() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _write_json(root / "svar" / "normalized" / "sweden_lake_registry.geojson", {})

        rows = build_source_spatiotemporal_posture_payload(root)["rows"]
        assert isinstance(rows, list)
        svar = next(row for row in rows if row["source_key"] == "svar")
        assert svar["availability_status"] == "refused"
        assert svar["record_count"] is None
        assert svar["numeric_interval_record_count"] is None
        assert svar["refusal_reasons"] == ("invalid_governing_normalized_registry",)

        report = build_sweden_lake_evidence_richness_report(
            context_root=root,
            human_localities=(),
            animal_localities=(),
        )
        assert report.candidate_count == 0
        assert report.methodology["candidate_source"] == "svar_registry_invalid"
        assert report.methodology["availability_status"] == "blocked"
        assert report.methodology["refusal_reason"] == "governing_svar_registry_invalid"


def test_svar_lake_candidates_exclude_engineered_and_wetland_names() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _write_json(
            root / "svar" / "normalized" / "sweden_lake_registry.geojson",
            {
                "type": "FeatureCollection",
                "features": [
                    _svar_polygon_feature(
                        record_id="3001",
                        name="Hornsjön",
                        latitude=57.0,
                        longitude=14.0,
                        area_km2=1.4,
                    ),
                    _svar_polygon_feature(
                        record_id="3002",
                        name="Kvarndammen",
                        latitude=57.02,
                        longitude=14.02,
                        area_km2=0.08,
                    ),
                    _svar_polygon_feature(
                        record_id="3003",
                        name="Frösslundamossen",
                        latitude=57.04,
                        longitude=14.04,
                        area_km2=0.12,
                    ),
                ],
            },
        )
        for relative_path in (
            root / "neotoma" / "normalized" / "nordic_pollen_sites.geojson",
            root / "landclim" / "normalized" / "nordic_pollen_site_sequences.geojson",
            root / "sead" / "normalized" / "nordic_environmental_sites.geojson",
            root / "raa" / "normalized" / "sweden_archaeology_density.geojson",
        ):
            _write_json(relative_path, {"type": "FeatureCollection", "features": []})

        report = build_sweden_lake_evidence_richness_report(
            context_root=root,
            human_localities=(
                _locality("Hornsjön cluster", 57.01, 14.01, sample_count=4),
            ),
            animal_localities=(),
        )

        assert report.candidate_count == 1
        assert [
            assessment.candidate.lake_name for assessment in report.assessments
        ] == ["Hornsjön"]


def test_svar_lake_candidates_flag_duplicate_registry_names() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _write_json(
            root / "svar" / "normalized" / "sweden_lake_registry.geojson",
            {
                "type": "FeatureCollection",
                "features": [
                    _svar_polygon_feature(
                        record_id="2001",
                        name="Lillsjön",
                        latitude=57.93223,
                        longitude=16.38903,
                    ),
                    _svar_polygon_feature(
                        record_id="2002",
                        name="Lillsjön",
                        latitude=57.08333,
                        longitude=12.53333,
                        lake_name_status="water_surface_name",
                    ),
                ],
            },
        )
        _write_json(
            root / "neotoma" / "normalized" / "nordic_pollen_sites.geojson",
            {"type": "FeatureCollection", "features": []},
        )
        _write_json(
            root / "landclim" / "normalized" / "nordic_pollen_site_sequences.geojson",
            {"type": "FeatureCollection", "features": []},
        )
        _write_json(
            root / "sead" / "normalized" / "nordic_environmental_sites.geojson",
            {"type": "FeatureCollection", "features": []},
        )
        _write_json(
            root / "raa" / "normalized" / "sweden_archaeology_density.geojson",
            {"type": "FeatureCollection", "features": []},
        )

        report = build_sweden_lake_evidence_richness_report(
            context_root=root,
            human_localities=(
                _locality("Lillsjön east cluster", 57.94, 16.39, sample_count=2),
                _locality("Lillsjön west cluster", 57.09, 12.54, sample_count=1),
            ),
            animal_localities=(),
        )

        assert report.candidate_count == 2
        labels = [assessment.candidate.lake_label for assessment in report.assessments]
        assert all(label.startswith("Lillsjön (") for label in labels)
        duplicate_named = next(
            assessment.candidate
            for assessment in report.assessments
            if assessment.candidate.lake_registry_id == "2002"
        )
        assert "duplicate_sweden_name" in duplicate_named.ambiguity_flags
        assert "non_official_registry_name" not in duplicate_named.ambiguity_flags


def test_lake_candidates_do_not_merge_different_nearby_lakes() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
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
                        name="Bjäresjösjön",
                        latitude=55.4560,
                        longitude=13.7560,
                        description="Lake basin with chronology.",
                    ),
                    _point_feature(
                        source="Neotoma",
                        layer_key="neotoma-pollen",
                        layer_label="Neotoma pollen sites",
                        category="Pollen",
                        country="Sweden",
                        record_id="n2",
                        name="Bjärsjöholmssjön",
                        latitude=55.4520,
                        longitude=13.7818,
                        description="Nearby but distinct lake basin.",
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
            {"type": "FeatureCollection", "features": []},
        )
        _write_json(
            root / "raa" / "normalized" / "sweden_archaeology_density.geojson",
            {"type": "FeatureCollection", "features": []},
        )

        report = build_sweden_lake_evidence_richness_report(
            context_root=root,
            human_localities=(),
            animal_localities=(),
        )

        assert report.candidate_count == 2
        assert {
            assessment.candidate.lake_name for assessment in report.assessments
        } == {
            "Bjäresjösjön",
            "Bjärsjöholmssjön",
        }


def test_lake_candidates_flag_duplicate_names_and_source_position_notes() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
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
                        record_id="3288",
                        name="M. Lommesjön",
                        latitude=56.2000,
                        longitude=13.1000,
                        description="Lake basin with uncertain publication position.",
                    ),
                    _point_feature(
                        source="Neotoma",
                        layer_key="neotoma-pollen",
                        layer_label="Neotoma pollen sites",
                        category="Pollen",
                        country="Sweden",
                        record_id="31818",
                        name="Lillsjön",
                        latitude=57.93223,
                        longitude=16.38903,
                        description="Lake basin in Småland.",
                    ),
                    _point_feature(
                        source="Neotoma",
                        layer_key="neotoma-pollen",
                        layer_label="Neotoma pollen sites",
                        category="Pollen",
                        country="Sweden",
                        record_id="3238",
                        name="Lillsjön",
                        latitude=57.08333,
                        longitude=12.53333,
                        description="Lake basin in Halland.",
                    ),
                ],
            },
        )
        _write_json(
            root / "neotoma" / "raw" / "neotoma_pollen_sites.json",
            {
                "generated_on": "2026-06-22",
                "source": "Neotoma",
                "datasettype": "pollen",
                "site_count": 1,
                "dataset_count": 1,
                "rows": [
                    {
                        "siteid": 3288,
                        "sitename": "M. Lommesjön",
                        "notes": (
                            "We assume that the site is Lake Lommesjön. "
                            "However, another lake also called Lommesjön is found "
                            "approx. 1 km NE and the position is not clear in the publication."
                        ),
                    }
                ],
            },
        )
        _write_json(
            root / "landclim" / "normalized" / "nordic_pollen_site_sequences.geojson",
            {"type": "FeatureCollection", "features": []},
        )
        _write_json(
            root / "sead" / "normalized" / "nordic_environmental_sites.geojson",
            {"type": "FeatureCollection", "features": []},
        )
        _write_json(
            root / "raa" / "normalized" / "sweden_archaeology_density.geojson",
            {"type": "FeatureCollection", "features": []},
        )

        report = build_sweden_lake_evidence_richness_report(
            context_root=root,
            human_localities=(),
            animal_localities=(),
        )

        labels = {assessment.candidate.lake_label for assessment in report.assessments}
        assert any(label.startswith("Lillsjön (") for label in labels)
        lommesjon = next(
            assessment.candidate
            for assessment in report.assessments
            if assessment.candidate.lake_name == "Lommesjön"
        )
        assert "source_position_note" in lommesjon.ambiguity_flags
        assert "position is not clear" in lommesjon.ambiguity_note


def test_conflicting_source_owners_do_not_transfer_ranked_evidence(
    tmp_path: Path,
) -> None:
    source = [
        _svar_polygon_feature(
            record_id="shared", name="Alpha", latitude=57.0, longitude=14.0
        ),
        _svar_polygon_feature(
            record_id="shared", name="Beta", latitude=58.0, longitude=14.0
        ),
        _svar_polygon_feature(
            record_id="good", name="Gamma", latitude=57.01, longitude=14.0
        ),
        _svar_polygon_feature(
            record_id="u1", name="Delta", latitude=57.02, longitude=14.0
        ),
        _svar_polygon_feature(
            record_id="u2", name="Epsilon", latitude=57.03, longitude=14.0
        ),
    ]
    for item in source[-2:]:
        item["properties"]["sjoid"] = None
    for rows in (source, source[::-1]):
        _write_json(
            tmp_path / "svar/normalized/sweden_lake_registry.geojson",
            {"type": "FeatureCollection", "features": rows},
        )
        report = build_sweden_lake_evidence_richness_report(
            context_root=tmp_path,
            human_localities=[_locality("near", 57.02, 14.0, sample_count=1)],
            animal_localities=[],
        )
        candidates = [row.candidate for row in report.assessments]
        assert {candidate.lake_name for candidate in candidates} == {"Gamma"}
        assert "uuid-u1" not in str(report.as_dict())
        assert "uuid-u2" not in str(report.as_dict())
        review = report.methodology["source_owner_review"]
        assert review["conflicting_registry_id"] == 2
        assert review["conflicting_location_id_count"] == 1
        assert review["uuid_only"] == 2
        assert "Alpha" not in str(review) and "Beta" not in str(review)
        assert "shared" not in str(review)


def test_quarantined_owner_pollen_never_transfers_to_ranked_lake(
    tmp_path: Path,
) -> None:
    source = [
        _svar_polygon_feature(
            record_id="shared", name="Lake Alpha", latitude=57.0, longitude=14.0
        ),
        _svar_polygon_feature(
            record_id="shared", name="Lake Elsewhere", latitude=58.0, longitude=14.0
        ),
        _svar_polygon_feature(
            record_id="good", name="Lake Alpha", latitude=57.02, longitude=14.0
        ),
    ]
    pollen = _point_feature(
        source="Neotoma",
        layer_key="neotoma-pollen",
        layer_label="Pollen",
        category="Pollen",
        country="Sweden",
        record_id="p1",
        name="Lake Alpha",
        latitude=57.0,
        longitude=14.0,
        description="Lake basin",
    )
    _write_json(
        tmp_path / "neotoma/normalized/nordic_pollen_sites.geojson",
        {"type": "FeatureCollection", "features": [pollen]},
    )
    for rows in (source, source[::-1]):
        _write_json(
            tmp_path / "svar/normalized/sweden_lake_registry.geojson",
            {"type": "FeatureCollection", "features": rows},
        )
        report = build_sweden_lake_evidence_richness_report(
            context_root=tmp_path,
            human_localities=[_locality("near", 57.02, 14.0, sample_count=1)],
            animal_localities=[],
        )
        assert report.candidate_count == 1
        candidate = report.assessments[0].candidate
        assert candidate.lake_registry_id == "good"
        assert candidate.direct_pollen_record_count == 0
        assert all(
            score.nearby_pollen_lake_count == 0
            for score in report.assessments[0].band_scores
        )
        assert all("p1" not in record for record in candidate.supporting_source_records)
        assert all(
            "p1" not in anchor.source_record
            for anchor in candidate.temporal_context_points
        )
        assert (
            report.methodology["source_owner_review"]["withheld_pollen_point_count"]
            == 1
        )


def test_unnamed_missing_owner_blocks_full_report_transfer(tmp_path: Path) -> None:
    missing = _svar_polygon_feature(
        record_id="missing", name="", latitude=57.0, longitude=14.0
    )
    missing["properties"].update(
        {
            "sjoid": None,
            "record_id": None,
            "sj_uuid": "private-uuid",
            "register_name": "",
        }
    )
    good = _svar_polygon_feature(
        record_id="good", name="Lake Alpha", latitude=57.02, longitude=14.0
    )
    pollen = _point_feature(
        source="Neotoma",
        layer_key="neotoma-pollen",
        layer_label="Pollen",
        category="Pollen",
        country="Sweden",
        record_id="p1",
        name="Lake Alpha",
        latitude=57.0,
        longitude=14.0,
        description="Lake basin",
    )
    _write_json(
        tmp_path / "neotoma/normalized/nordic_pollen_sites.geojson",
        {"type": "FeatureCollection", "features": [pollen]},
    )
    _write_json(
        tmp_path / "svar/normalized/sweden_lake_registry.geojson",
        {"type": "FeatureCollection", "features": [missing, good]},
    )
    report = build_sweden_lake_evidence_richness_report(
        context_root=tmp_path,
        human_localities=[_locality("near", 57.02, 14.0, sample_count=1)],
        animal_localities=[],
    )
    assert report.candidate_count == 1
    assert report.assessments[0].candidate.direct_pollen_record_count == 0
    assert report.methodology["source_owner_review"]["withheld_pollen_point_count"] == 1
    assert "private-uuid" not in str(report.as_dict())


def test_mapped_area_requires_qualified_unit_and_does_not_reward_unknown(
    tmp_path: Path,
) -> None:
    import hashlib

    source = [
        _svar_polygon_feature(
            record_id="a", name="Alpha", latitude=57.0, longitude=14.0, area_km2=1.0
        ),
        _svar_polygon_feature(
            record_id="b", name="Beta", latitude=57.01, longitude=14.0, area_km2=1.0
        ),
        _svar_polygon_feature(
            record_id="c", name="Gamma", latitude=57.02, longitude=14.0, area_km2=0.0
        ),
        _svar_polygon_feature(
            record_id="d", name="Delta", latitude=57.03, longitude=14.0, area_km2=1.0
        ),
    ]
    source[0]["properties"]["area_km2"] = True
    source[1]["properties"]["area_km2"] = None
    source[2]["properties"]["area_unit"] = "km2"
    source[3]["properties"]["area_unit"] = "km2"
    path = tmp_path / "svar/normalized/sweden_lake_registry.geojson"
    _write_json(path, {"type": "FeatureCollection", "features": source})
    source_bytes = path.read_bytes()
    report = build_sweden_lake_evidence_richness_report(
        context_root=tmp_path,
        human_localities=[_locality("near", 57.02, 14.0, sample_count=1)],
        animal_localities=[],
    )
    candidates = {row.candidate.lake_name: row.candidate for row in report.assessments}
    assert candidates["Alpha"].lake_area_km2 is None
    assert candidates["Beta"].lake_area_km2 is None
    assert candidates["Gamma"].lake_area_km2 == 0
    assert candidates["Delta"].lake_area_km2 == 1
    assert (
        candidates["Alpha"].lake_sampling_fit
        == candidates["Beta"].lake_sampling_fit
        == 0
    )
    assert candidates["Gamma"].lake_sampling_fit > 0
    assert "mapped_area_invalid_type" in candidates["Alpha"].lake_sampling_notes
    assert (
        report.methodology["source_registry_sha256"]
        == hashlib.sha256(source_bytes).hexdigest()
    )
    assert path.read_bytes() == source_bytes


def test_svar_area_source_change_during_loading_is_refused(
    tmp_path: Path, monkeypatch
) -> None:
    from bijux_pollenomics.analysis.fieldwork.evidence_richness.service import (
        svar_report,
    )

    path = tmp_path / "svar/normalized/sweden_lake_registry.geojson"
    _write_json(
        path,
        {
            "type": "FeatureCollection",
            "features": [
                _svar_polygon_feature(
                    record_id="a", name="Alpha", latitude=57.0, longitude=14.0
                )
            ],
        },
    )
    original = svar_report._load_sweden_svar_lakes

    def changed(path_arg, *, include_unnamed=False, coordinate_refusals=None):
        rows = original(
            path_arg,
            include_unnamed=include_unnamed,
            coordinate_refusals=coordinate_refusals,
        )
        path_arg.write_text(path_arg.read_text() + " ")
        return rows

    monkeypatch.setattr(svar_report, "_load_sweden_svar_lakes", changed)
    with pytest.raises(ValueError, match="SVAR source changed"):
        build_sweden_lake_evidence_richness_report(
            context_root=tmp_path, human_localities=[], animal_localities=[]
        )


def test_invalid_svar_coordinate_is_refused_before_full_scoring(tmp_path: Path) -> None:
    invalid = _svar_polygon_feature(
        record_id="bad", name="Bad", latitude=57.0, longitude=13.0
    )
    invalid["geometry"] = {"type": "Point", "coordinates": [373, 57]}
    valid = _svar_polygon_feature(
        record_id="good", name="Good", latitude=57.0, longitude=13.0
    )
    _write_json(
        tmp_path / "svar/normalized/sweden_lake_registry.geojson",
        {"type": "FeatureCollection", "features": [invalid, valid]},
    )
    report = build_sweden_lake_evidence_richness_report(
        context_root=tmp_path,
        human_localities=[_locality("near", 57.0, 13.0, sample_count=1)],
        animal_localities=[],
    )
    assert [row.candidate.lake_registry_id for row in report.assessments] == ["good"]
    assert report.methodology["source_owner_review"][
        "source_coordinate_refusal_counts"
    ] == {"longitude_out_of_range": 1}


@pytest.mark.parametrize(
    ("coordinates", "reason", "expected"),
    [
        ([373, 57], "source_coordinate_refusal_counts", {"longitude_out_of_range": 1}),
        ([13, 57], "source_owner_unavailable_count", 1),
    ],
)
def test_unreadable_svar_owner_cannot_disappear_before_full_scoring(
    tmp_path: Path, coordinates, reason, expected
) -> None:
    invalid = {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": coordinates},
        "properties": None,
    }
    valid = _svar_polygon_feature(
        record_id="good", name="Lake Alpha", latitude=57.02, longitude=13.0
    )
    pollen = _point_feature(
        source="Neotoma",
        layer_key="neotoma-pollen",
        layer_label="Pollen",
        category="Pollen",
        country="Sweden",
        record_id="p1",
        name="Lake Alpha",
        latitude=57.0,
        longitude=13.0,
        description="Lake basin",
    )
    _write_json(
        tmp_path / "neotoma/normalized/nordic_pollen_sites.geojson",
        {"type": "FeatureCollection", "features": [pollen]},
    )
    _write_json(
        tmp_path / "svar/normalized/sweden_lake_registry.geojson",
        {"type": "FeatureCollection", "features": [invalid, valid]},
    )
    report = build_sweden_lake_evidence_richness_report(
        context_root=tmp_path,
        human_localities=[_locality("near", 57.02, 13.0, sample_count=1)],
        animal_localities=[],
    )
    from collections import Counter

    from bijux_pollenomics.analysis.fieldwork.evidence_richness.inputs import (
        _load_sweden_svar_lakes,
    )

    refusals = Counter()
    _load_sweden_svar_lakes(
        tmp_path / "svar/normalized/sweden_lake_registry.geojson",
        coordinate_refusals=refusals,
    )
    observed = (
        {
            key: value
            for key, value in refusals.items()
            if key != "source_owner_unavailable"
        }
        if reason == "source_coordinate_refusal_counts"
        else refusals["source_owner_unavailable"]
    )
    assert observed == expected
    assert report.candidate_count == 0
    assert report.methodology["refusal_reason"] == "governing_svar_registry_invalid"


def test_full_report_discloses_refused_pollen_coordinate_without_wrapping(
    tmp_path: Path,
) -> None:
    import hashlib

    invalid = _point_feature(
        source="Neotoma",
        layer_key="neotoma-pollen",
        layer_label="Pollen",
        category="Pollen",
        country="Sweden",
        record_id="bad",
        name="Lake Alpha",
        latitude=57.0,
        longitude=373.0,
        description="Lake basin",
    )
    path = tmp_path / "neotoma/normalized/nordic_pollen_sites.geojson"
    _write_json(path, {"type": "FeatureCollection", "features": [invalid]})
    original = path.read_bytes()
    report = build_sweden_lake_evidence_richness_report(
        context_root=tmp_path, human_localities=[], animal_localities=[]
    )
    assert report.candidate_count == 0
    review = report.methodology["pollen_coordinate_review"]
    assert review["refusal_counts"] == {"longitude_out_of_range": 1}
    assert review["source_sha256"] == [hashlib.sha256(original).hexdigest()]
    assert path.read_bytes() == original


def test_full_report_discloses_unknown_pollen_source_country(tmp_path: Path) -> None:
    path = tmp_path / "neotoma/normalized/nordic_pollen_sites.geojson"
    _write_json(
        path, {"type": "FeatureCollection", "features": [None, {"properties": {}}]}
    )
    report = build_sweden_lake_evidence_richness_report(
        context_root=tmp_path, human_localities=[], animal_localities=[]
    )
    assert report.methodology["pollen_coordinate_review"][
        "source_inventory_counts"
    ] == {
        "source_feature_not_object": 1,
        "source_country_unavailable": 1,
    }
