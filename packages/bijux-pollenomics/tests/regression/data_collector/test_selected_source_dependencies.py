"""Selected collection must not invoke unrelated animal evidence refresh."""

from pathlib import Path
from types import SimpleNamespace

import pytest

from bijux_pollenomics.adna.governance.contracts import (
    materialize_adna_governance_contracts,
)
from bijux_pollenomics.collection.workflow.collection import collect_data


def test_fresh_aadr_collection_has_no_animal_source_dependency(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics.collection.workflow import collection

    def offline_download(*, output_root: Path, version: str) -> SimpleNamespace:
        path = output_root / version / "fixture.anno"
        path.parent.mkdir(parents=True)
        path.write_text("offline controlled capture\n", encoding="utf-8")
        return SimpleNamespace(downloaded_files=(path,))

    def no_network(*args: object, **kwargs: object) -> None:
        raise AssertionError("selected-source control must remain offline")

    monkeypatch.setattr(collection, "download_aadr_anno_files", offline_download)
    monkeypatch.setattr("socket.socket.connect", no_network)
    root = tmp_path / "data"
    incomplete = root / "adna/governance/source_library/projects/incomplete/native.txt"
    incomplete.parent.mkdir(parents=True)
    incomplete.write_text("untouched source evidence", encoding="utf-8")
    report = collect_data(root, ("aadr",), version="v66")
    assert incomplete.read_text(encoding="utf-8") == "untouched source evidence"
    with pytest.raises(ValueError, match="source-library project surface contract"):
        materialize_adna_governance_contracts(root)
    assert report.collected_sources == ("aadr",)
    assert report.aadr_file_count == 1
    assert report.summary_path.is_file()
    assert (root / "aadr/v66/fixture.anno").is_file()
    assert not (
        root / "adna/species/equus_caballus/normalized/sample_records.json"
    ).exists()
    assert not (root / "adna/governance/source_library/project_registry.json").exists()


def test_selected_source_failure_keeps_previous_release_and_summary(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics.collection.workflow import collection

    root = tmp_path / "data"
    old = root / "aadr/v66/original.anno"
    old.parent.mkdir(parents=True)
    old.write_text("prior source", encoding="utf-8")
    summary = root / "collection_summary.json"
    summary.write_text("prior summary", encoding="utf-8")

    def fail_download(*, output_root: Path, version: str) -> SimpleNamespace:
        candidate = output_root / version / "incomplete.anno"
        candidate.parent.mkdir(parents=True)
        candidate.write_text("incomplete", encoding="utf-8")
        raise ValueError("controlled source failure")

    monkeypatch.setattr(collection, "download_aadr_anno_files", fail_download)
    with pytest.raises(ValueError, match="controlled source failure"):
        collect_data(root, ("aadr",), version="v66")
    assert old.read_text(encoding="utf-8") == "prior source"
    assert summary.read_text(encoding="utf-8") == "prior summary"
    assert not (root / "aadr/v66/incomplete.anno").exists()
