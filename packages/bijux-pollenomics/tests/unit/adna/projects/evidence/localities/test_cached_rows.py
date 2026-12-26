"""Locality row caches are isolated and reset at publication boundaries."""

from pathlib import Path
from types import SimpleNamespace
from typing import cast


def test_cached_worksheet_rows_are_isolated_and_refresh_with_source_library(
    tmp_path: Path, monkeypatch
) -> None:
    from bijux_pollenomics.adna.projects.evidence.localities import (
        publication,
        worksheets,
    )
    from bijux_pollenomics.adna.projects.evidence.localities.cache_control import (
        clear_locality_evidence_caches,
    )

    source = tmp_path / "site.txt"
    source.write_text("first")
    calls = []

    def evidence(_project):
        calls.append(1)
        return (
            SimpleNamespace(
                site_label=source.read_text(),
                political_entity="Sweden",
                source_artifact_path="source.txt",
                source_artifact_kind="table",
                source_locator="row:1",
                project_accession="project",
                species_latin_name="species",
                exact_source_text="source evidence",
            ),
        )

    monkeypatch.setattr(
        worksheets, "build_project_sample_locality_evidence_rows", lambda *_: ()
    )
    monkeypatch.setattr(worksheets, "resolve_project_context_site_evidence", evidence)
    monkeypatch.setattr(
        worksheets, "resolve_project_context_coordinate_provenance", lambda *_: ()
    )
    clear_locality_evidence_caches()
    first = worksheets.build_project_locality_worksheet_rows(tmp_path, "project")
    assert first[0]["original_locality_text"] == "first"
    first[0]["original_locality_text"] = "caller mutation"
    again = worksheets.build_project_locality_worksheet_rows(tmp_path, "project")
    assert again[0]["original_locality_text"] == "first"
    assert len(calls) == 1
    source.write_text("other")
    observed = []

    def inspect_publication(root):
        observed.append(
            worksheets.build_project_locality_worksheet_rows(root, "project")
        )
        raise RuntimeError("stop after observing publication boundary")

    monkeypatch.setattr(
        publication, "build_sample_locality_conflict_ledger", inspect_publication
    )
    import pytest

    with pytest.raises(RuntimeError, match="publication boundary"):
        publication.materialize_project_sample_locality_evidence_library(tmp_path)
    assert observed[0][0]["original_locality_text"] == "other"
    assert len(calls) == 2
    clear_locality_evidence_caches()


def test_nested_mutation_cannot_change_cached_rows() -> None:
    from bijux_pollenomics.adna.projects.evidence.localities.cached_rows import (
        isolated_cached_rows,
    )

    calls = []

    @isolated_cached_rows
    def build(key: str) -> tuple[dict[str, object], ...]:
        calls.append(key)
        return ({"nested": {"labels": ["original"]}},)

    first = build("source")
    nested = cast(dict[str, list[str]], first[0]["nested"])
    nested["labels"].append("mutated")
    assert build("source") == ({"nested": {"labels": ["original"]}},)
    assert calls == ["source"]
    build.cache_clear()
    assert build("source") == ({"nested": {"labels": ["original"]}},)
    assert calls == ["source", "source"]
