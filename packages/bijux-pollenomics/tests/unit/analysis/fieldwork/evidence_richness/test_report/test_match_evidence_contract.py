"""Keep fieldwork distance, name, position and timing evidence separately owned."""

from collections import Counter
import json
from pathlib import Path
from typing import cast

from bijux_pollenomics.analysis import (
    build_sweden_lake_evidence_richness_report,
    write_lake_evidence_richness_json,
)
from bijux_pollenomics.analysis.fieldwork.evidence_richness.candidates.matching import (
    _registry_pollen_match_role,
)
from bijux_pollenomics.analysis.fieldwork.evidence_richness.inputs import (
    _load_sweden_neotoma_position_notes,
    _load_sweden_pollen_points,
    _load_sweden_svar_lakes,
)
from bijux_pollenomics.collection.contracts.occurrence_chronology import (
    ContextOccurrenceSupport,
)
from bijux_pollenomics.core import build_temporal_semantics

from .support import _locality, _point_feature, _svar_polygon_feature, _write_json


def _pollen(
    record: str,
    name: str,
    lat: float,
    *,
    start: int | None = None,
    end: int | None = None,
) -> dict[str, object]:
    return _point_feature(
        source="Neotoma",
        layer_key="neotoma-pollen",
        layer_label="Neotoma pollen sites",
        category="Pollen",
        country="Sweden",
        record_id=record,
        name=name,
        latitude=lat,
        longitude=14.0,
        description="Lake basin with a pollen profile.",
        time_start_bp=start,
        time_end_bp=end,
    )


def _write_pollen(root: Path, features: list[dict[str, object]]) -> None:
    _write_json(
        root / "neotoma/normalized/nordic_pollen_sites.geojson",
        {
            "type": "FeatureCollection",
            "features": features,
        },
    )


def test_registry_keeps_name_only_support_and_its_warnings_separate(
    tmp_path: Path,
) -> None:
    lake = _svar_polygon_feature(
        record_id="qualified",
        name="Lake Bergsjön",
        latitude=57,
        longitude=14,
        area_km2=1,
    )
    _write_json(
        tmp_path / "svar/normalized/sweden_lake_registry.geojson",
        {
            "type": "FeatureCollection",
            "features": [lake],
        },
    )
    _write_pollen(
        tmp_path,
        [
            _pollen("101", "Lake Nearby", 57.006),
            _pollen("102", "Lake Bergsjön", 57.049),
            _pollen("103", "Lake Unrelated", 57.049),
        ],
    )
    note = "Coordinates are approximate and location is uncertain."
    _write_json(
        tmp_path / "neotoma/raw/neotoma_pollen_sites.json",
        {
            "rows": [
                {"siteid": 102, "notes": note},
                {"siteid": 101, "notes": "Ordinary source description."},
            ]
        },
    )
    assert _load_sweden_neotoma_position_notes(tmp_path) == {
        "101": "Ordinary source description.",
        "102": note,
    }
    report = build_sweden_lake_evidence_richness_report(
        context_root=tmp_path,
        human_localities=(_locality("Human", 57, 14, sample_count=1),),
        animal_localities=(),
        radii_km=(10,),
    )
    [assessment] = report.assessments
    recorded = assessment.candidate
    assert recorded.direct_pollen_record_count == 1
    assert {p.source_record for p in recorded.supporting_source_points} == {
        "svar-lakes:qualified",
        "neotoma-pollen:101",
    }
    [related] = recorded.name_matched_pollen_context
    assert related.source_record == "neotoma-pollen:102"
    assert related.evidence_role == "name_matched_pollen_context"
    assert related.position_note == related.source_note == note
    assert "source_position_note" in recorded.ambiguity_flags
    assert note in recorded.ambiguity_note
    assert all(
        anchor.position_note is None for anchor in recorded.supporting_source_points
    )
    output = tmp_path / "fieldwork-evidence.json"
    write_lake_evidence_richness_json(output, report)
    [published] = json.loads(output.read_text(encoding="utf-8"))["assessments"]
    [name_match] = published["candidate"]["name_matched_pollen_context"]
    assert name_match["source_note"] == name_match["position_note"] == note
    anchors = {
        row["source_record"]: row
        for row in published["candidate"]["supporting_source_points"]
    }
    assert (
        anchors["neotoma-pollen:101"]["source_note"] == "Ordinary source description."
    )
    assert "position_note" not in anchors["neotoma-pollen:101"]
    assert "source_note" not in anchors["svar-lakes:qualified"]
    diagnostics = cast(dict[str, object], report.methodology["identity_diagnostics"])
    assert diagnostics["pollen_proximity_limit_km"] == 2.0
    assert diagnostics["pollen_name_context_limit_km"] == 10.0


def test_chained_cluster_discloses_span_and_uses_the_modal_source_coordinate(
    tmp_path: Path,
) -> None:
    _write_pollen(
        tmp_path,
        [
            _pollen(str(201 + index), "Lake Chain", latitude)
            for index, latitude in enumerate((57.0, 57.0, 57.015, 57.0151, 57.030))
        ],
    )
    report = build_sweden_lake_evidence_richness_report(
        context_root=tmp_path,
        human_localities=(),
        animal_localities=(),
        radii_km=(10,),
    )
    [assessment] = report.assessments
    candidate = assessment.candidate
    assert candidate.coordinate_spread_km > 3.3
    assert candidate.latitude == 57.0
    assert (
        candidate.coordinate_resolution_method
        == "modal_source_coordinate_with_distance_tiebreak"
    )
    assert "linked_coordinates_span_beyond_match_distance" in candidate.ambiguity_flags
    assert "each link" in candidate.ambiguity_note


def test_retained_stentjarn_pair_is_a_proximity_match_in_its_recorded_geometry() -> (
    None
):
    repository = Path(__file__).resolve().parents[8]
    registry = repository / "data/svar/review/sweden_lake_candidate_registry.geojson"
    [lake] = [
        row
        for row in _load_sweden_svar_lakes(registry, include_unnamed=True)
        if row.lake_registry_id == "700370-132007"
    ]
    [pollen] = [
        point
        for point in _load_sweden_pollen_points(repository / "data")
        if point.layer_key == "neotoma-pollen" and point.record_id == "28855"
    ]
    assert _registry_pollen_match_role(lake, pollen) == "direct_lake_evidence"


def test_fallback_timing_uses_only_the_neighbor_occurrences_owned_by_each_candidate(
    tmp_path: Path,
) -> None:
    # The two records with identifier 302 are different source-point occurrences.
    # Their coordinates and their dated versus refused source support must not be merged.
    target = _pollen("301", "Lake Focal", 57.0)
    undated_near = _pollen("302", "Lake Undated", 57.02)
    dated_far = _pollen("302", "Lake Outside", 57.45)
    overlap = _pollen("303", "Lake Overlap", 57.05)
    disjoint = _pollen("304", "Lake Disjoint", 57.075)

    def support(feature: dict[str, object], name: str, date: int) -> None:
        fields = cast(dict[str, object], feature["properties"])
        fields["occurrence_supports"] = [
            ContextOccurrenceSupport(
                name,
                date,
                date,
                build_temporal_semantics(
                    source_family="controlled_source",
                    evidence_class="sead_dating_range",
                    precision_posture="linked_record_interval",
                    comparability_posture="numeric_interval",
                    time_start_bp=date,
                    time_end_bp=date,
                ).as_dict(),
            ).as_dict()
        ]

    support(dated_far, "remote-date", 3000)
    support(overlap, "near-date", 3200)
    support(disjoint, "disjoint-date", 7100)
    _write_pollen(tmp_path, [target, undated_near, dated_far, overlap, disjoint])
    report = build_sweden_lake_evidence_richness_report(
        context_root=tmp_path,
        human_localities=(_locality("Human", 57, 14, sample_count=1),),
        animal_localities=(),
        radii_km=(10,),
    )
    focal = next(
        item for item in report.assessments if item.candidate.lake_name == "Focal"
    )
    [band] = focal.band_scores
    assert focal.candidate.time_aware_direct_pollen_records == 0
    assert band.nearby_pollen_lake_count == 3
    assert band.time_aware_pollen_site_count == 2
    assert band.human_overlap_pollen_site_count == 1


def test_geometry_labels_follow_the_actual_source_type(tmp_path: Path) -> None:
    polygon = _svar_polygon_feature(
        record_id="polygon",
        name="Lake Polygon",
        latitude=57,
        longitude=14,
        area_km2=1,
    )
    point = _svar_polygon_feature(
        record_id="point",
        name="Lake Point",
        latitude=57.03,
        longitude=14,
        area_km2=1,
    )
    point["geometry"] = {"type": "Point", "coordinates": [14, 57.03]}
    cast(dict[str, object], point["properties"])["source_geometry_type"] = "Polygon"
    line = _svar_polygon_feature(
        record_id="line",
        name="Lake Line",
        latitude=57.05,
        longitude=14,
        area_km2=1,
    )
    line["geometry"] = {"type": "LineString", "coordinates": [[14, 57.05], [14, 57.06]]}
    invalid = _svar_polygon_feature(
        record_id="invalid",
        name="Lake Invalid",
        latitude=57,
        longitude=14,
        area_km2=1,
    )
    invalid["geometry"] = {
        "type": "Polygon",
        "coordinates": [
            [
                [13.99, 56.99],
                [14.01, 57.01],
                [13.99, 57.01],
                [14.01, 56.99],
                [13.99, 56.99],
            ]
        ],
    }
    infile = tmp_path / "geometry.geojson"
    _write_json(
        infile,
        {"type": "FeatureCollection", "features": [polygon, point, line, invalid]},
    )
    refusals: Counter[str] = Counter()
    admitted = _load_sweden_svar_lakes(infile, coordinate_refusals=refusals)
    assert {
        row.lake_registry_id: row.coordinate_resolution_method for row in admitted
    } == {
        "polygon": "svar_polygon_representative_point",
        "point": "svar_source_point",
    }
    assert refusals == {"geometry_type_unsupported": 1, "invalid_polygon_topology": 1}
