"""Tracked animal materialization stability tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from bijux_pollenomics.adna.species.tracked_data import (
    materialize_tracked_species_adna,
)
from tests.support.adna_sources import copy_governed_adna_sources
from tests.support.repository import REPOSITORY_ROOT

pytestmark = pytest.mark.generated_artifacts


def test_tracked_species_materialization_reaches_a_fixed_point_in_one_run(
    tmp_path: Path,
) -> None:
    data_root = tmp_path / "data"
    copy_governed_adna_sources(data_root)
    materialize_tracked_species_adna(data_root)
    first = {
        path.relative_to(data_root): path.read_bytes()
        for path in data_root.rglob("*")
        if path.is_file()
    }
    cattle_readme = first[Path("adna/species/bos_taurus/README.md")].decode("utf-8")
    assert "- Direct-coordinate rows: `24`" in cattle_readme
    progress = json.loads(
        first[Path("adna/governance/source_library/source_recovery_progress.json")]
    )
    accounting = progress["sample_evidence_depth_accounting"]
    assert accounting["counted_sample_rows"] == 1482
    assert accounting["project_source_master_final_sample_rows"] == 1482
    assert accounting["source_master_species_alignment"] == "aligned"

    species_root = data_root / "adna/species"
    retained_root = REPOSITORY_ROOT / "data/adna/species"
    generated_paths = sorted(species_root.glob("*/normalized/sample_records.json"))
    retained_paths = sorted(retained_root.glob("*/normalized/sample_records.json"))
    assert {path.parts[-3] for path in generated_paths} == {
        path.parts[-3] for path in retained_paths
    }
    all_ids: set[str] = set()
    for generated_path in generated_paths:
        retained_path = retained_root / generated_path.relative_to(species_root)
        generated = json.loads(generated_path.read_text(encoding="utf-8"))
        retained = json.loads(retained_path.read_text(encoding="utf-8"))
        generated_ids = [
            row["identity"]["stable_token"] for row in generated["samples"]
        ]
        retained_ids = [row["identity"]["stable_token"] for row in retained["samples"]]
        assert len(generated_ids) == len(set(generated_ids))
        assert set(generated_ids) == set(retained_ids)
        assert all_ids.isdisjoint(generated_ids)
        all_ids.update(generated_ids)
    assert len(all_ids) == accounting["counted_sample_rows"]

    materialize_tracked_species_adna(data_root)
    second = {
        path.relative_to(data_root): path.read_bytes()
        for path in data_root.rglob("*")
        if path.is_file()
    }

    assert second == first
