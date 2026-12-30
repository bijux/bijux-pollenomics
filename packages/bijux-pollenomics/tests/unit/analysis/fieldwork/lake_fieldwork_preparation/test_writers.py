"""Reviewable fieldwork JSON and CSV writer tests."""

import csv
from dataclasses import replace
import json
from pathlib import Path
import tempfile

import pytest

from bijux_pollenomics.analysis import (
    write_lake_fieldwork_preparation_csv,
    write_lake_fieldwork_preparation_json,
)

from .support import _report, _report_with_radii


def test_lake_fieldwork_preparation_writers_emit_reviewable_files() -> None:
    report = _report()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        json_path = root / "sweden_lake_fieldwork_preparation_v66.json"
        csv_path = root / "sweden_lake_fieldwork_preparation_v66.csv"

        write_lake_fieldwork_preparation_json(json_path, report)
        write_lake_fieldwork_preparation_csv(csv_path, report)

        payload = json.loads(json_path.read_text(encoding="utf-8"))
        assert payload["row_count"] == 2

        with csv_path.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))

        assert rows[0]["fieldwork_rank"] == "1"
        assert float(rows[0]["fieldwork_shortlist_score"]) > 0.0
        assert rows[0]["lake_registry_id"] == "test-lake-clear"
        assert rows[0]["preparation_posture"] == "fieldwork_review_ready"
        assert rows[0]["human_context_posture"] == "core_human_adna_context"
        assert rows[0]["scenario_consistency_posture"] == "high"
        assert (
            "confirm the exact Swedish lake registry match before field planning"
            in rows[1]["required_actions"]
        )


def test_fixed_preparation_exports_preserve_previous_files_on_sparse_request(
    tmp_path: Path,
) -> None:
    report = _report_with_radii((10, 20, 30, 50))
    for name, writer in (
        ("lake.csv", write_lake_fieldwork_preparation_csv),
        ("lake.json", write_lake_fieldwork_preparation_json),
    ):
        path = tmp_path / name
        path.write_bytes(b"previous publication\n")
        with pytest.raises(ValueError, match=r"missing 40 km"):
            writer(path, report)
        assert path.read_bytes() == b"previous publication\n"
        writer(path, _report())
        assert path.read_bytes() != b"previous publication\n"


def test_sparse_richness_report_renders_actual_markdown_and_map(tmp_path: Path) -> None:
    from bijux_pollenomics.analysis import (
        render_lake_evidence_richness_markdown,
        write_lake_evidence_richness_map_html,
    )

    report = replace(
        _report_with_radii((10, 30)),
        methodology={
            "candidate_derivation": "controlled lake candidates",
            "archaeology_note": "controlled archaeology",
            "animal_note": "controlled animal evidence",
        },
    )
    markdown = render_lake_evidence_richness_markdown(report)
    assert "Distance bands: 10 km, 30 km" in markdown
    assert "Unavailable without the 10, 20, 30 and 50 km bands." in markdown
    assert "— | — | — |" in markdown
    assert "Missing distance bands are shown as —" in markdown

    path = tmp_path / "lakes.html"
    write_lake_evidence_richness_map_html(
        path, report, version="test", generated_on="2026-12-30"
    )
    html = path.read_text()
    assert "lake-evidence-10km" in html
    assert "lake-evidence-30km" in html
    assert "lake-evidence-fieldwork" not in html
