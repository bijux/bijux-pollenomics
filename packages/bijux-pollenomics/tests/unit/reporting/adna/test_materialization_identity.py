"""Duplicate sample identities cannot overwrite existing publication artifacts."""

import json
from pathlib import Path

import pytest

from bijux_pollenomics.reporting.adna import materialization
from bijux_pollenomics.reporting.adna.country_outputs import service


def test_duplicate_sample_refusal_precedes_publication_writes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "adna/species/sheep/normalized/sample_records.json"
    path.parent.mkdir(parents=True)
    row = {"identity": {"stable_token": "sheep:sample:one"}}
    path.write_text(json.dumps({"samples": [row, row]}), encoding="utf-8")
    atlas = tmp_path / "adna/final/atlas"
    atlas.mkdir(parents=True)
    sentinel = atlas / "animal_atlas_point_candidates.json"
    sentinel.write_bytes(b"preserve existing output")
    monkeypatch.setattr(
        materialization, "build_tracked_animal_atlas_evidence_rows", lambda _: ()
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
    monkeypatch.setattr(
        service, "build_tracked_animal_atlas_evidence_rows", lambda _: ()
    )
    with pytest.raises(ValueError, match="duplicate animal sample stable token"):
        materialization.materialize_animal_publication_artifacts(tmp_path)
    assert sentinel.read_bytes() == b"preserve existing output"
    assert not (tmp_path / "adna/final/countries").exists()
