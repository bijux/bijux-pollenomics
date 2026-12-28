"""Position notes remain attached to the native Neotoma site identity."""

import json
from pathlib import Path

import pytest

from bijux_pollenomics.analysis.fieldwork.evidence_richness import (
    build_sweden_lake_evidence_richness_report,
)
from tests.unit.analysis.fieldwork.evidence_richness.test_report.support import (
    _point_feature,
    _write_json,
)


def _context(root: Path, raw: str, record_ids: tuple[str, ...] = ("1.0",)) -> None:
    target = root / "neotoma/raw/neotoma_pollen_sites.json"
    target.parent.mkdir(parents=True)
    target.write_text(raw, encoding="utf-8")
    features = [
        _point_feature(
            source="Neotoma",
            layer_key="neotoma-pollen",
            layer_label="Neotoma pollen sites",
            category="Pollen",
            country="Sweden",
            record_id=record_id,
            name=("Lake Alder", "Lake Birch")[index],
            latitude=56.0 + index,
            longitude=13.0,
            description="Lake basin",
        )
        for index, record_id in enumerate(record_ids)
    ]
    _write_json(
        root / "neotoma/normalized/nordic_pollen_sites.geojson",
        {"type": "FeatureCollection", "features": features},
    )


def _report(root: Path) -> object:
    return build_sweden_lake_evidence_richness_report(
        context_root=root, human_localities=(), animal_localities=()
    )


def test_lossy_site_token_refuses_before_notes_are_joined(tmp_path: Path) -> None:
    raw = (
        '{"rows":[{"siteid":1.0,"notes":"Position is not clear: first"},'
        '{"siteid":1.0000000000000001,"notes":"Another possibility: second"}]}'
    )
    _context(tmp_path, raw)
    with pytest.raises(ValueError, match="site.*precision"):
        _report(tmp_path)


@pytest.mark.parametrize(
    "raw",
    [
        '{"rows":[{"siteid":1.0,"siteid":2.0,"notes":"Position is not clear"}]}',
        '{"rows":[],"rows":[{"siteid":1.0,"notes":"Position is not clear"}]}',
    ],
)
def test_duplicate_members_refuse_ambiguous_note_sources(
    tmp_path: Path, raw: str
) -> None:
    _context(tmp_path, raw)
    with pytest.raises(ValueError, match="duplicate"):
        _report(tmp_path)


def test_exact_site_notes_reach_matching_lake_candidates(tmp_path: Path) -> None:
    raw = (
        '{"metadata":{"siteid":1.0000000000000001},"rows":['
        '{"siteid":1.0,"notes":"Position is not clear: first",'
        '"collectionunits":[{"collectionunitid":1.0000000000000001,'
        '"datasets":[{"datasetid":1.0000000000000001}]}]},'
        '{"siteid":1.0000000000000002,"notes":"Another possibility: second"}]}'
    )
    _context(tmp_path, raw, ("1.0", "1.0000000000000002"))
    report = build_sweden_lake_evidence_richness_report(
        context_root=tmp_path, human_localities=(), animal_localities=()
    )
    notes = {
        item.candidate.lake_name: item.candidate.ambiguity_note
        for item in report.assessments
    }
    assert notes["Alder"] == "Position is not clear: first"
    assert notes["Birch"] == "Another possibility: second"


@pytest.mark.parametrize(
    "other_note",
    [
        "Coordinates are not approximate. Coring took place in May.",
        "  Geographic coordinates may be wrong.\nCheck the field notebook.  ",
        "The exact site location could not be determined.",
    ],
)
def test_fallback_retains_verbatim_notes_separately_from_curated_warnings(
    tmp_path: Path,
    other_note: str,
) -> None:
    note = "Coordinates are approximate and location is uncertain."
    raw = json.dumps(
        {"rows": [{"siteid": 1, "notes": note}, {"siteid": 2, "notes": other_note}]}
    )
    _context(tmp_path, raw, ("1", "2"))
    report = build_sweden_lake_evidence_richness_report(
        context_root=tmp_path, human_localities=(), animal_localities=()
    )
    candidates = {row.candidate.lake_name: row.candidate for row in report.assessments}
    warning = candidates["Alder"]
    assert warning.supporting_source_points[0].position_note == note
    assert warning.supporting_source_points[0].source_note == note
    assert "source_position_note" in warning.ambiguity_flags
    assert warning.ambiguity_note == note
    other = candidates["Birch"]
    assert other.supporting_source_points[0].position_note is None
    assert other.supporting_source_points[0].as_dict()["source_note"] == other_note
    assert "source_position_note" not in other.ambiguity_flags
    assert (
        other.ambiguity_note
        == "Unclassified site notes are retained in the source evidence."
    )


@pytest.mark.parametrize(
    ("token", "record_id"),
    [("1e23", "1e+23"), ("9007199254740993", "9007199254740993"), ('"1"', "1")],
)
def test_supported_site_identity_forms_retain_their_notes(
    tmp_path: Path, token: str, record_id: str
) -> None:
    _context(
        tmp_path,
        '{"rows":[{"siteid":' + token + ',"notes":"Position is not clear"}]}',
        (record_id,),
    )
    report = build_sweden_lake_evidence_richness_report(
        context_root=tmp_path, human_localities=(), animal_localities=()
    )
    assert report.assessments[0].candidate.ambiguity_note == "Position is not clear"


def test_absent_raw_inventory_remains_optional(tmp_path: Path) -> None:
    _context(tmp_path, '{"rows":[]}')
    (tmp_path / "neotoma/raw/neotoma_pollen_sites.json").unlink()
    report = build_sweden_lake_evidence_richness_report(
        context_root=tmp_path, human_localities=(), animal_localities=()
    )
    assert report.candidate_count == 1
    assert not report.assessments[0].candidate.ambiguity_note
