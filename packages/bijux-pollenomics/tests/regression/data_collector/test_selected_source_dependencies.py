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
    animal = next(
        row
        for row in report.source_family_state_rows
        if row.source_key == "animal_adna"
    )
    assert animal.coverage_metrics == {
        "animal_species_count": None,
        "animal_project_count": None,
        "animal_sample_count": None,
    }
    assert "zero_coverage_metrics" not in animal.blocking_reasons
    assert "unavailable_governed_coverage_metrics" in animal.blocking_reasons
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


def test_animal_species_coverage_requires_owned_exports_not_scaffolds(
    tmp_path: Path,
) -> None:
    import json

    from bijux_pollenomics.collection.contracts.families.metrics import (
        _animal_adna_metrics,
    )
    from bijux_pollenomics.collection.workflow.planning.layout import (
        ensure_curated_species_adna_layout,
    )

    root = tmp_path / "data"
    ensure_curated_species_adna_layout(root)
    truth_path = root / "adna/governance/animal_sample_foundation_truth.json"
    registry_path = root / "adna/governance/source_library/project_registry.json"
    registry_path.write_text('{"rows":[]}', encoding="utf-8")
    truth_path.write_text('{"summary":{"sample_row_count":0}}', encoding="utf-8")
    assert _animal_adna_metrics(root)["animal_species_count"] is None

    species_rows: list[dict[str, object]] = [
        {"species_latin_name": "Equus caballus", "sample_row_count": 1},
        {"species_latin_name": "Equus asinus", "sample_row_count": 0},
    ]
    truth: dict[str, object] = {
        "schema_version": "animal-sample-foundation-truth.v1",
        "summary": {"tracked_species_count": 2, "sample_row_count": 1},
        "species_rows": species_rows,
    }
    truth_path.write_text(json.dumps(truth), encoding="utf-8")

    def write_export(
        slug: str,
        name: str,
        samples: list[dict[str, object]],
        refusals: list[dict[str, object]],
    ) -> Path:
        path = root / "adna/species" / slug / "normalized/sample_records.json"
        path.write_text(
            json.dumps(
                {
                    "schema_version": "adna-sample-record-export.v1",
                    "species_latin_name": name,
                    "admitted_sample_count": len(samples),
                    "refused_sample_count": len(refusals),
                    "samples": samples,
                    "sample_refusals": refusals,
                }
            ),
            encoding="utf-8",
        )
        return path

    write_export("equus_caballus", "Equus caballus", [{}], [])
    assert _animal_adna_metrics(root)["animal_species_count"] is None
    donkey = write_export("equus_asinus", "Equus asinus", [], [{}])
    assert _animal_adna_metrics(root)["animal_species_count"] == 2
    write_export("equus_caballus", "Equus caballus", [], [])
    assert _animal_adna_metrics(root)["animal_species_count"] is None
    write_export("equus_caballus", "Equus caballus", [{}], [])
    species_rows[1] = species_rows[0].copy()
    truth_path.write_text(json.dumps(truth), encoding="utf-8")
    assert _animal_adna_metrics(root)["animal_species_count"] is None
    species_rows[1] = {
        "species_latin_name": "Equus asinus",
        "sample_row_count": 0,
    }
    truth_path.write_text(json.dumps(truth), encoding="utf-8")
    donkey.write_text(
        donkey.read_text(encoding="utf-8").replace(
            '"Equus asinus"', '"Equus caballus"'
        ),
        encoding="utf-8",
    )
    assert _animal_adna_metrics(root)["animal_species_count"] is None
    donkey.write_text(
        '{"schema_version":"adna-sample-record-export.v1","species_latin_name":"Equus asinus","species_latin_name":"Equus asinus"}',
        encoding="utf-8",
    )
    assert _animal_adna_metrics(root)["animal_species_count"] is None
