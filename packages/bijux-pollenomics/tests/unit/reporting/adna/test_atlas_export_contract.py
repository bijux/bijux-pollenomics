"""The animal atlas CSV is a display projection of structured evidence rows."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from bijux_pollenomics.adna.governance.audit_catalogs.repository import (
    _atlas_locality_count,
)
from bijux_pollenomics.core.tabular import render_csv_rows
from bijux_pollenomics.reporting.adna import materialization
from tests.support.repository import REPOSITORY_ROOT


def _materialize_rows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, rows: list[dict[str, object]]
) -> Path:
    monkeypatch.setattr(materialization, "load_country_sample_lookup", lambda _: {})
    monkeypatch.setattr(
        materialization,
        "build_tracked_animal_atlas_evidence_rows",
        lambda _: tuple(SimpleNamespace(as_dict=lambda row=row: row) for row in rows),
    )
    monkeypatch.setattr(
        materialization,
        "build_animal_atlas_candidate_accountability",
        lambda _: {"rows": []},
    )
    monkeypatch.setattr(
        materialization,
        "render_animal_atlas_candidate_accountability_markdown",
        lambda _: "",
    )
    empty = SimpleNamespace(
        sample_rows=(), species_rows=(), localities=(), citations=(), warnings=()
    )
    monkeypatch.setattr(
        materialization, "build_country_animal_output_bundle", lambda **_: empty
    )
    materialization.materialize_animal_publication_artifacts(tmp_path)
    return tmp_path / "adna/final/atlas"


def test_materializer_preserves_structured_rows_and_evidence_identity(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rows = [
        {
            "evidence_row_id": "row:å",
            "species_latin_name": "Equus caballus",
            "inclusion_notes": ["a;b", "Åland"],
            "sample_chronologies": [{"sample_id": "é;1", "dates": [0, 12]}],
        },
        {
            "evidence_row_id": "row:empty",
            "species_latin_name": "Equus caballus",
            "inclusion_notes": [],
            "sample_chronologies": [],
        },
    ]
    atlas = _materialize_rows(tmp_path, monkeypatch, rows)
    payload = json.loads((atlas / "animal_atlas_point_candidates.json").read_text())
    assert payload == {
        "schema_version": "animal-atlas-point-candidates.v1",
        "row_count": 2,
        "rows": rows,
    }
    csv_rows = list(
        csv.DictReader(
            io.StringIO((atlas / "animal_atlas_point_candidates.csv").read_text())
        )
    )
    by_id = {row["evidence_row_id"]: row for row in payload["rows"]}
    assert set(by_id) == {row["evidence_row_id"] for row in csv_rows}
    assert by_id["row:å"]["inclusion_notes"] == ["a;b", "Åland"]
    assert (
        csv_rows[0]["inclusion_notes"].split(";") != by_id["row:å"]["inclusion_notes"]
    )
    assert csv_rows[1]["inclusion_notes"] == ""
    assert by_id["row:empty"]["sample_chronologies"] == []
    (atlas / "animal_atlas_point_candidates.csv").write_text("not a source record\n")
    assert _atlas_locality_count(tmp_path, "Equus caballus") == 2


def test_empty_population_and_heterogeneous_csv_schema(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    atlas = _materialize_rows(tmp_path, monkeypatch, [])
    assert json.loads((atlas / "animal_atlas_point_candidates.json").read_text()) == {
        "schema_version": "animal-atlas-point-candidates.v1",
        "row_count": 0,
        "rows": [],
    }
    assert (atlas / "animal_atlas_point_candidates.csv").read_text() == ""
    assert render_csv_rows(({"id": "a", "note": ""}, {"id": "b"})) == (
        "id,note\na,\nb,\n"
    )
    with pytest.raises(ValueError, match="fields not in fieldnames"):
        render_csv_rows(({"id": "a"}, {"id": "b", "note": "extra"}))


def test_retained_csv_and_json_share_the_evidence_row_population() -> None:
    atlas = REPOSITORY_ROOT / "data/adna/final/atlas"
    payload = json.loads((atlas / "animal_atlas_point_candidates.json").read_text())
    rows = payload["rows"]
    assert payload["schema_version"] == "animal-atlas-point-candidates.v1"
    assert payload["row_count"] == len(rows)
    ids = [row["evidence_row_id"] for row in rows]
    assert all(isinstance(identity, str) and identity for identity in ids)
    assert len(set(ids)) == len(ids)
    csv_text = (atlas / "animal_atlas_point_candidates.csv").read_text()
    assert csv_text == render_csv_rows(tuple(rows))
    assert [
        row["evidence_row_id"] for row in csv.DictReader(io.StringIO(csv_text))
    ] == ids
