"""A selected run must not overwrite other retained populations with run zeros."""

from hashlib import md5, sha256
import json
from pathlib import Path
import shutil
from types import SimpleNamespace
from typing import Any

import pytest

from bijux_pollenomics.collection.contracts.families import (
    build_source_family_state_matrix_payload,
)
from bijux_pollenomics.collection.contracts.families.metrics import (
    retained_coverage_counts,
)
from bijux_pollenomics.collection.workflow.collection import collect_data
from bijux_pollenomics.collection.workflow.materialization.repository_snapshot import (
    materialize_repository_source_summary_products,
)

_RETAINED = {
    "landclim/normalized/landclim_bibliography.json": "0cd9135596d43eb378bbf2bf793125d726bfffd4062e295523779fb8f6e956c9",
    "landclim/normalized/landclim_summary.json": "8942012a4b0ca5a81f2dc175c39cd007838a044b342880ff6677adbf5ac9dbb1",
    "landclim/normalized/nordic_pollen_site_sequences.csv": "863de4e75eaba242af105a7fff9b3a7d5267d58fabbf8a6340d41a0bbe9b7284",
    "landclim/normalized/nordic_pollen_site_sequences.geojson": "916b2fec1433c85f306a00e050a6bbfdd11534d561c5f7983eb51329f3be1853",
    "landclim/normalized/nordic_reveals_grid_cells.geojson": "4b5219d18441843651fcc668aca5f8075cc1d07af014f0f1385d79cdecaabf3b",
    "landclim/normalized/nordic_reveals_temporal_grid_cells.geojson": "2c04cff11aee3ea191540ef00084854402f90ebe8c3b09e0605d22827d29b15e",
    "neotoma/normalized/nordic_pollen_sites.csv": "e559fc233086dd8e98d184699f25712739ef2932ea878c64f54bdae50380a508",
    "neotoma/normalized/nordic_pollen_sites.geojson": "21c20db0766ea1391d13d6a851ff96255447256ab2655cccf7057194aa85184c",
}


def _repo() -> Path:
    return next(
        path
        for path in Path(__file__).resolve().parents
        if (path / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )


def _matrix(root: Path) -> dict[str, dict[str, Any]]:
    payload = json.loads(
        (root / "source_family_evidence_stage_matrix.json").read_text()
    )
    return {row["source_key"]: row for row in payload["rows"]}


def _download(*, output_root: Path, version: str) -> SimpleNamespace:
    path = output_root / version / "fixture.anno"
    path.parent.mkdir(parents=True)
    path.write_text("offline controlled capture\n", encoding="utf-8")
    return SimpleNamespace(downloaded_files=(path,))


def test_partial_collection_preserves_retained_coverage_and_rebuild(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics.collection.workflow import collection

    root = tmp_path / "data"
    for relative, digest in _RETAINED.items():
        source_path = _repo() / "data" / relative
        assert sha256(source_path.read_bytes()).hexdigest() == digest
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source_path, target)
    materialize_repository_source_summary_products(root, version="v66")
    before = _matrix(root)
    monkeypatch.setattr(collection, "download_aadr_anno_files", _download)
    monkeypatch.setattr(
        "socket.socket.connect", lambda *a, **kw: pytest.fail("offline test")
    )
    result = collect_data(root, ("aadr",), version="v66")
    after = _matrix(root)
    assert result.landclim_site_count == 0 and result.neotoma_point_count == 0
    expected = {
        "landclim": {
            "landclim_site_count": 490,
            "landclim_grid_cell_count": 77,
            "landclim_temporal_grid_feature_count": 2515,
        },
        "neotoma": {"neotoma_point_count": 193},
    }
    for source, metrics in expected.items():
        assert before[source]["coverage_metrics"] == metrics
        assert after[source]["coverage_metrics"] == metrics
        assert "zero_coverage_metrics" not in after[source]["blocking_reasons"]
        summary_row = next(
            row for row in result.source_family_state_rows if row.source_key == source
        )
        assert summary_row.coverage_metrics == metrics
    for relative, digest in _RETAINED.items():
        assert sha256((root / relative).read_bytes()).hexdigest() == digest
    materialize_repository_source_summary_products(root, version="v66")
    rebuilt = _matrix(root)
    for source in expected:
        assert rebuilt[source] == after[source]


def test_absent_malformed_and_empty_retained_sources_are_distinct(
    tmp_path: Path,
) -> None:
    root = tmp_path / "data"
    root.mkdir()
    absent = retained_coverage_counts(root, version="v66")
    assert absent["landclim_site_count"] is None
    assert absent["neotoma_point_count"] is None
    path = root / "neotoma/normalized/nordic_pollen_sites.geojson"
    path.parent.mkdir(parents=True)
    for invalid in (
        "not json",
        '{"type":"FeatureCollection","features":[],"features":[]}',
        '{"type":"FeatureCollection","features":[null]}',
    ):
        path.write_text(invalid, encoding="utf-8")
        assert (
            retained_coverage_counts(root, version="v66")["neotoma_point_count"] is None
        )
    path.write_text('{"type":"FeatureCollection","features":[]}', encoding="utf-8")
    counts = retained_coverage_counts(root, version="v66")
    assert counts["neotoma_point_count"] == 0
    payload = build_source_family_state_matrix_payload(
        root, counts=counts, version="v66"
    )
    raw_rows = payload["rows"]
    assert isinstance(raw_rows, list)
    rows = {row["source_key"]: row for row in raw_rows}
    assert "zero_coverage_metrics" in rows["neotoma"]["blocking_reasons"]
    assert "zero_coverage_metrics" not in rows["landclim"]["blocking_reasons"]
    assert (
        "unavailable_governed_coverage_metrics" in rows["landclim"]["blocking_reasons"]
    )


def test_partial_metric_population_is_unknown_not_a_true_zero(tmp_path: Path) -> None:
    root = tmp_path / "data"
    path = root / "landclim/normalized/nordic_pollen_site_sequences.geojson"
    path.parent.mkdir(parents=True)
    path.write_text('{"type":"FeatureCollection","features":[]}', encoding="utf-8")
    counts = retained_coverage_counts(root, version="v66")
    payload = build_source_family_state_matrix_payload(
        root, counts=counts, version="v66"
    )
    raw_rows = payload["rows"]
    assert isinstance(raw_rows, list)
    row = next(row for row in raw_rows if row["source_key"] == "landclim")
    assert row["coverage_metrics"]["landclim_site_count"] == 0
    assert row["coverage_metrics"]["landclim_grid_cell_count"] is None
    assert "zero_coverage_metrics" not in row["blocking_reasons"]
    assert "unavailable_governed_coverage_metrics" in row["blocking_reasons"]


def test_aadr_coverage_requires_manifest_owned_intact_panels(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = tmp_path / "data"
    release = root / "aadr/v66"
    panel = release / "1240k/v66.1240K.aadr.PUB.anno"
    panel.parent.mkdir(parents=True)
    raw = b"controlled panel\n"
    panel.write_bytes(raw)
    manifest = {
        "source": "AADR",
        "requested_version": "v66",
        "downloaded_files": ["1240k/" + panel.name],
        "anno_files": [
            {
                "dataset_name": "1240k",
                "filename": panel.name,
                "filesize": len(raw),
                "md5": md5(raw, usedforsecurity=False).hexdigest(),
            }
        ],
    }
    (release / "release_manifest.json").write_text(
        json.dumps(manifest), encoding="utf-8"
    )
    assert retained_coverage_counts(root, version="v66")["aadr_file_count"] == 1
    from bijux_pollenomics.collection.sources.aadr.materialization import inputs

    validate_panel = inputs._validate_panel_snapshot

    def change_after_validation(item: object, *, governed_root: Path) -> str:
        digest = validate_panel(item, governed_root=governed_root)  # type: ignore[arg-type]
        panel.write_bytes(b"different panel\n")
        return digest

    with monkeypatch.context() as patch:
        patch.setattr(inputs, "_validate_panel_snapshot", change_after_validation)
        assert retained_coverage_counts(root, version="v66")["aadr_file_count"] is None
    panel.write_bytes(b"different panel\n")
    assert retained_coverage_counts(root, version="v66")["aadr_file_count"] is None
    panel.unlink()
    manifest["downloaded_files"] = []
    manifest["anno_files"] = []
    (release / "release_manifest.json").write_text(
        json.dumps(manifest), encoding="utf-8"
    )
    assert retained_coverage_counts(root, version="v66")["aadr_file_count"] is None
