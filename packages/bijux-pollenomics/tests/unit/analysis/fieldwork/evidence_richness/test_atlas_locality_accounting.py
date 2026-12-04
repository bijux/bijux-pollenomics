"""Captured atlas decisions account for each selected locality occurrence."""

from __future__ import annotations

from hashlib import sha256
import json
import os
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest

from bijux_pollenomics.adna.governance.atlas_candidates import service
from bijux_pollenomics.adna.governance.atlas_candidates.accounting import (
    CapturedAtlasLocalityAccounting,
)
from bijux_pollenomics.adna.governance.atlas_candidates.point_inputs import (
    ANIMAL_POINT_PATHS,
    AnimalPointInputs,
    capture_animal_point_inputs,
    use_animal_point_inputs,
)
from bijux_pollenomics.adna.governance.atlas_candidates.service import (
    build_captured_atlas_locality_accounting,
    build_tracked_animal_atlas_evidence_rows,
)
from bijux_pollenomics.adna.species.definitions import build_species_support_matrix

from .test_animal_scope_sensitivity import _inventory


def test_accounting_copies_caller_owned_metadata() -> None:
    sources = {"species": "present"}
    identity: dict[str, object] = {"species": {"selected": {"sha256": "abc"}}}
    result = CapturedAtlasLocalityAccounting.from_snapshot((), (), sources, identity)
    sources["species"] = "changed"
    cast(dict[str, object], identity["species"]).clear()
    assert result.locality_sources["species"] == "present"
    assert result.input_identity == {"species": {"selected": {"sha256": "abc"}}}


def test_selected_accounting_conserves_occurrences_and_legacy_rows() -> None:
    root = Path(os.environ.get("BIJUX_TEST_DATA_ROOT", "data"))
    if not (root / "adna/species").is_dir():
        pytest.skip("retained animal source data is unavailable")
    captured = capture_animal_point_inputs(root, _inventory(root))
    with pytest.raises(ValueError, match="active"):
        build_captured_atlas_locality_accounting(root, captured)
    with use_animal_point_inputs(captured, root):
        result = build_captured_atlas_locality_accounting(root, captured)
        legacy = build_tracked_animal_atlas_evidence_rows(root)
    assert result.rows == legacy
    assert len(result.decisions) == 549
    assert sum(x.stage == "admitted" for x in result.decisions) == len(legacy) == 167
    assert len({(x.species_slug, x.occurrence_index) for x in result.decisions}) == 549
    before = result.input_identity
    changed = result.input_identity
    cast(dict[str, object], changed["species"]).clear()
    assert result.input_identity == before
    with pytest.raises(TypeError):
        cast(Any, result.locality_sources)["invented"] = "present"


def _captured_localities(root: Path, value: object | None) -> AnimalPointInputs:
    species = [
        s for s in build_species_support_matrix() if s.latin_name != "Homo sapiens"
    ]
    buffers = {s.slug: None for s in species}
    pins = {s.slug: None for s in species}
    rows: dict[str, bytes | None] = dict.fromkeys(ANIMAL_POINT_PATHS)
    if value is not None:
        rows["normalized/locality_summaries.json"] = json.dumps(value).encode()
    buffers[species[0].slug] = rows  # type: ignore[assignment]
    pins[species[0].slug] = {  # type: ignore[assignment]
        key: sha256(body).hexdigest() if body is not None else None
        for key, body in rows.items()
    }
    return AnimalPointInputs(root, buffers, pins)


def test_missing_empty_and_malformed_locality_sources(tmp_path: Path) -> None:
    for value, expected in ((None, "file_absent"), ({"localities": []}, "present")):
        captured = _captured_localities(tmp_path, value)
        with use_animal_point_inputs(captured, tmp_path):
            result = build_captured_atlas_locality_accounting(tmp_path, captured)
        assert not result.decisions
        assert expected in result.locality_sources.values()
        assert "species_absent" in result.locality_sources.values()
    captured = _captured_localities(tmp_path, {"localities": [None]})
    with (
        use_animal_point_inputs(captured, tmp_path),
        pytest.raises(ValueError, match="row is malformed"),
    ):
        build_captured_atlas_locality_accounting(tmp_path, captured)
    with (
        use_animal_point_inputs(captured, tmp_path),
        pytest.raises(ValueError, match="active"),
    ):
        build_captured_atlas_locality_accounting(tmp_path / "other", captured)


@pytest.mark.parametrize(
    "stage",
    [
        "project_unavailable",
        "locality_identity_unavailable",
        "coordinate_provenance_unavailable",
        "coordinate_not_mappable",
        "coordinates_unavailable",
        "sample_ownership_unavailable",
        "animal_scope_unavailable",
        "sample_chronology_unsupported",
        "site_evidence_unavailable",
        "admitted",
        "duplicate_admitted",
        "flattening_error",
        "chronology_error",
    ],
)
def test_first_decision_follows_owner_branch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stage: str
) -> None:
    locality: dict[str, object] = {
        "identity": {"stable_token": "site"},
        "locality": "site",
        "project_accessions": ["P"],
        "coordinates": {"latitude": 55.0, "longitude": 12.0},
    }
    if stage == "project_unavailable":
        locality["project_accessions"] = []
    elif stage == "locality_identity_unavailable":
        locality["identity"] = None
    elif stage == "coordinates_unavailable":
        locality["coordinates"] = None
    localities = [locality, locality] if stage == "duplicate_admitted" else [locality]
    captured = _captured_localities(tmp_path, {"localities": localities})
    species = next(
        s for s in build_species_support_matrix() if s.latin_name != "Homo sapiens"
    )
    monkeypatch.setattr(service, "build_species_support_matrix", lambda: [species])
    sample = {
        "identity": {"stable_token": "sample"},
        "locality_identity": {"stable_token": "site"},
        "project_accession": "P",
        "inclusion_status": "site_curated",
    }
    monkeypatch.setattr(
        service,
        "_load_sample_rows",
        lambda _: [] if stage == "sample_ownership_unavailable" else [sample],
    )
    for name in (
        "_load_coordinate_provenance_lookup",
        "_load_site_evidence_lookup",
        "_load_citation_lookup",
        "_load_review_lookup",
        "_load_project_animal_scope_lookup",
    ):
        monkeypatch.setattr(service, name, lambda _: {})
    lookup_calls = 0

    def lookup(*args: object, **kwargs: object) -> dict[str, str] | None:
        nonlocal lookup_calls
        lookup_calls += 1
        if stage == "coordinate_provenance_unavailable" or (
            stage == "site_evidence_unavailable" and lookup_calls == 2
        ):
            return None
        return {
            "mapping_posture": "refused"
            if stage == "coordinate_not_mappable"
            else "mappable_point"
        }

    monkeypatch.setattr(service, "_lookup_project_locality_row", lookup)

    def flattening(**_: object) -> None:
        if stage == "flattening_error":
            raise ValueError("owner flattening error")

    monkeypatch.setattr(service, "_assert_no_project_level_flattening", flattening)
    monkeypatch.setattr(
        service,
        "_project_sample_animal_scope_for",
        lambda *a, **k: (
            None if stage == "animal_scope_unavailable" else "domesticated_core"
        ),
    )

    def chronologies(*args: object, **kwargs: object) -> tuple[SimpleNamespace, ...]:
        if stage == "chronology_error":
            raise ValueError("owner chronology error")
        return (SimpleNamespace(chronology="valid"),)

    monkeypatch.setattr(service, "_resolve_sample_chronologies", chronologies)
    monkeypatch.setattr(
        service,
        "_atlas_chronology_supports_publication",
        lambda _: stage != "sample_chronology_unsupported",
    )
    monkeypatch.setattr(
        service,
        "_build_evidence_row",
        lambda **k: SimpleNamespace(
            species_latin_name="animal",
            nordic_inclusion=True,
            primary_project_accession="P",
            site_record_id="site",
            evidence_row_id="row",
        ),
    )
    with use_animal_point_inputs(captured, tmp_path):
        if stage in {"flattening_error", "chronology_error"}:
            with pytest.raises(ValueError, match="owner .* error"):
                build_captured_atlas_locality_accounting(tmp_path, captured)
            return
        result = build_captured_atlas_locality_accounting(tmp_path, captured)
    observed = [
        (d.occurrence_index, d.stage, d.evidence_row_id) for d in result.decisions
    ]
    if stage == "duplicate_admitted":
        assert observed == [(0, "admitted", "row"), (1, "admitted", "row")]
    else:
        assert observed == [(0, stage, "row" if stage == "admitted" else None)]
