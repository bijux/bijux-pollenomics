"""Selected fieldwork consumes one captured atlas decision population."""

from __future__ import annotations

from dataclasses import replace
import os
from pathlib import Path

import pytest

from bijux_pollenomics.adna.governance.atlas_candidates.accounting import (
    CapturedAtlasLocalityAccounting,
)
from bijux_pollenomics.adna.governance.atlas_candidates.point_inputs import (
    AnimalPointInputs,
)
from bijux_pollenomics.adna.governance.atlas_candidates.service import (
    build_captured_atlas_locality_accounting,
)
from bijux_pollenomics.adna.species.definitions import build_species_support_matrix
from bijux_pollenomics.analysis.fieldwork.evidence_richness.service.animal_scope import (
    select_animal_scope,
)
from bijux_pollenomics.reporting.adna.country_outputs import service

from .test_animal_scope_sensitivity import _bundle, _inventory
from .test_selected_sample_capture import _snapshot


def test_selected_scope_projects_the_accounted_rows_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = Path(os.environ.get("BIJUX_TEST_DATA_ROOT", "data"))
    bundle = _bundle()
    original = build_captured_atlas_locality_accounting
    calls: list[AnimalPointInputs] = []

    def counted(
        path: Path, inputs: AnimalPointInputs
    ) -> CapturedAtlasLocalityAccounting:
        calls.append(inputs)
        return original(path, inputs)

    def forbidden(_: Path) -> object:
        raise AssertionError("selected projection reran the unaccounted atlas producer")

    monkeypatch.setattr(service, "build_captured_atlas_locality_accounting", counted)
    monkeypatch.setattr(service, "build_tracked_animal_atlas_evidence_rows", forbidden)
    selected = select_animal_scope(
        animal_bundle=bundle,
        source_data_root=root,
        point_input_inventory=_inventory(root),
    )
    assert len(calls) == 1
    account = selected.atlas_locality_accounting
    assert account["locality_occurrences"] == sum(
        account["first_decision_counts"].values()
    )
    assert account["atlas_emitted_rows"] == (
        account["country_projected_rows"] + account["not_projected_to_country_rows"]
    )


@pytest.mark.parametrize(
    "damage",
    [
        "omitted_decision",
        "different_input_identity",
        "refused_with_row",
        "fabricated_stage",
        "boolean_index",
    ],
)
def test_selected_scope_refuses_inconsistent_accounting(
    monkeypatch: pytest.MonkeyPatch, damage: str
) -> None:
    root = Path(os.environ.get("BIJUX_TEST_DATA_ROOT", "data"))
    bundle = _bundle()
    original = build_captured_atlas_locality_accounting

    def damaged(
        path: Path, inputs: AnimalPointInputs
    ) -> CapturedAtlasLocalityAccounting:
        accounting = original(path, inputs)
        if damage == "different_input_identity":
            return replace(accounting, _input_identity_json="{}")
        if damage == "boolean_index":
            index = next(
                i
                for i, row in enumerate(accounting.decisions)
                if row.occurrence_index == 1
            )
            decisions = list(accounting.decisions)
            decisions[index] = replace(decisions[index], occurrence_index=True)
            return replace(accounting, decisions=tuple(decisions))
        index = next(
            i for i, row in enumerate(accounting.decisions) if row.stage != "admitted"
        )
        if damage == "fabricated_stage":
            decisions = list(accounting.decisions)
            decisions[index] = replace(decisions[index], stage="fabricated")
            return replace(accounting, decisions=tuple(decisions))
        if damage == "refused_with_row":
            decisions = list(accounting.decisions)
            decisions[index] = replace(
                decisions[index], evidence_row_id=accounting.rows[0].evidence_row_id
            )
            return replace(accounting, decisions=tuple(decisions))
        return replace(
            accounting,
            decisions=accounting.decisions[:index] + accounting.decisions[index + 1 :],
        )

    monkeypatch.setattr(service, "build_captured_atlas_locality_accounting", damaged)
    with pytest.raises(ValueError, match="accounting is inconsistent"):
        select_animal_scope(
            animal_bundle=bundle,
            source_data_root=root,
            point_input_inventory=_inventory(root),
        )


@pytest.mark.parametrize("empty_file", [False, True])
def test_absent_and_empty_locality_sources_remain_distinct(
    tmp_path: Path, empty_file: bool
) -> None:
    animal = next(
        row
        for row in build_species_support_matrix()
        if row.latin_name != "Homo sapiens"
    )
    localities: dict[str, list[dict[str, object]]] | None = (
        {animal.slug: []} if empty_file else None
    )
    snapshot, _ = _snapshot(tmp_path, {animal.slug: []}, localities)
    bundle = service.build_country_animal_output_bundle(
        data_root=tmp_path, country="Sweden", version="test", generated_on="1970-01-01"
    )
    selected = select_animal_scope(
        animal_bundle=bundle,
        source_data_root=tmp_path,
        point_input_inventory=snapshot.expected_sha256,
    )
    account = selected.atlas_locality_accounting
    assert account["locality_occurrences"] == 0
    assert account["atlas_emitted_rows"] == 0
    assert account["locality_source_counts"]["species_absent"] > 0
    assert (
        account["locality_source_counts"]["present" if empty_file else "file_absent"]
        == 1
    )
