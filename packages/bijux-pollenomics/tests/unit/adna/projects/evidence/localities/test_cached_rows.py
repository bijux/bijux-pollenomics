"""Locality row caches are isolated and reset with source-library refresh."""

from pathlib import Path
from types import SimpleNamespace
from typing import cast


def test_cached_worksheet_rows_are_isolated_and_refresh_with_source_library(
    tmp_path: Path, monkeypatch
) -> None:
    from bijux_pollenomics.adna.projects.evidence.localities import worksheets
    from bijux_pollenomics.adna.sources.library.cache_control import (
        _clear_source_library_caches,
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
    _clear_source_library_caches()
    first = worksheets.build_project_locality_worksheet_rows(tmp_path, "project")
    assert first[0]["original_locality_text"] == "first"
    first[0]["original_locality_text"] = "caller mutation"
    again = worksheets.build_project_locality_worksheet_rows(tmp_path, "project")
    assert again[0]["original_locality_text"] == "first"
    assert len(calls) == 1
    source.write_text("other")
    _clear_source_library_caches()
    refreshed = worksheets.build_project_locality_worksheet_rows(tmp_path, "project")
    assert refreshed[0]["original_locality_text"] == "other"
    assert len(calls) == 2
    _clear_source_library_caches()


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
