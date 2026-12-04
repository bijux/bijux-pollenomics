"""Selected animal scoring must not reread the live global sample lookup."""

from __future__ import annotations

from hashlib import sha256
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from bijux_pollenomics.adna.governance.atlas_candidates import service as atlas_service
from bijux_pollenomics.adna.governance.atlas_candidates.point_inputs import (
    ANIMAL_POINT_PATHS,
    AnimalPointInputs,
    capture_animal_point_inputs,
    use_animal_point_inputs,
)
from bijux_pollenomics.adna.species.definitions import build_species_support_matrix
from bijux_pollenomics.analysis.fieldwork.evidence_richness.service.animal_scope import (
    select_animal_scope,
)
from bijux_pollenomics.reporting.adna.country_outputs import service
from bijux_pollenomics.reporting.adna.country_outputs.projection.samples import (
    load_country_sample_lookup,
    load_selected_animal_sample_lookup,
    require_selected_sample_owners,
)

from .test_animal_scope_sensitivity import _bundle, _inventory


def test_selected_bundle_uses_held_sample_inputs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = Path(os.environ.get("BIJUX_TEST_DATA_ROOT", "data"))
    bundle = _bundle()
    inventory = _inventory(root)

    def forbidden(_: Path) -> object:
        raise AssertionError("selected scoring reread the global sample lookup")

    monkeypatch.setattr(service, "load_country_sample_lookup", forbidden)
    selected = select_animal_scope(
        animal_bundle=bundle,
        source_data_root=root,
        point_input_inventory=inventory,
    )
    assert (
        selected.source_inventory["sample_lookup_scope"]
        == "captured_animal_species_only"
    )
    assert selected.source_inventory["global_sample_uniqueness"] == "not_checked"


def test_selected_bundle_refuses_conflicting_referenced_species(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = Path(os.environ.get("BIJUX_TEST_DATA_ROOT", "data"))
    bundle = _bundle()
    token = str(bundle.localities[0]["sample_record_ids"][0])  # type: ignore[index]
    loader = load_selected_animal_sample_lookup

    def contradicted(
        inputs: AnimalPointInputs,
    ) -> tuple[dict[str, dict[str, object]], dict[str, str]]:
        rows, owners = loader(inputs)
        rows[token]["species_latin_name"] = "Unrelated taxon"
        return rows, owners

    monkeypatch.setattr(service, "load_selected_animal_sample_lookup", contradicted)
    with pytest.raises(ValueError, match="species identity differs"):
        select_animal_scope(
            animal_bundle=bundle,
            source_data_root=root,
            point_input_inventory=_inventory(root),
        )


def _snapshot(
    root: Path,
    rows: dict[str, list[dict[str, object]]],
    locality_rows: dict[str, list[dict[str, object]]] | None = None,
) -> tuple[AnimalPointInputs, dict[str, str]]:
    species = {
        x.slug: x.latin_name
        for x in build_species_support_matrix()
        if x.latin_name != "Homo sapiens"
    }
    inventory: dict[str, dict[str, str | None] | None] = dict.fromkeys(species)
    for slug, samples in rows.items():
        path = root / "adna" / "species" / slug / "normalized" / "sample_records.json"
        path.parent.mkdir(parents=True)
        body = json.dumps({"samples": samples}).encode()
        path.write_bytes(body)
        pins: dict[str, str | None] = dict.fromkeys(ANIMAL_POINT_PATHS)
        pins["normalized/sample_records.json"] = sha256(body).hexdigest()
        if locality_rows is not None and slug in locality_rows:
            localities = path.with_name("locality_summaries.json")
            localities_body = json.dumps({"localities": locality_rows[slug]}).encode()
            localities.write_bytes(localities_body)
            pins["normalized/locality_summaries.json"] = sha256(
                localities_body
            ).hexdigest()
        inventory[slug] = pins
    return capture_animal_point_inputs(root, inventory), species


@pytest.mark.parametrize("case", ["matched", "wrong_project", "missing_locality"])
def test_selected_curated_sample_requires_captured_locality_project(
    tmp_path: Path, case: str
) -> None:
    animal = next(
        x for x in build_species_support_matrix() if x.latin_name != "Homo sapiens"
    )
    curated: dict[str, object] = {
        "identity": {"stable_token": "curated"},
        "locality_identity": {"stable_token": "site-a"},
        "project_accession": "project-b" if case == "wrong_project" else "project-a",
        "species_latin_name": animal.latin_name,
        "inclusion_status": "site_curated",
    }
    blocked: dict[str, object] = {
        "identity": {"stable_token": "blocked"},
        "project_accession": "unrelated",
        "inclusion_status": "sample_context_blocked",
    }
    locality: dict[str, object] = {
        "identity": {"stable_token": "site-a"},
        "project_accessions": ["project-a"],
    }
    localities = None if case == "missing_locality" else {animal.slug: [locality]}
    snapshot, _ = _snapshot(tmp_path, {animal.slug: [curated, blocked]}, localities)
    if case == "matched":
        lookup, _ = load_selected_animal_sample_lookup(snapshot)
        assert set(lookup) == {"curated", "blocked"}
    else:
        with pytest.raises(ValueError, match="locality|project"):
            load_selected_animal_sample_lookup(snapshot)


@pytest.mark.parametrize("duplicate_project", [False, True])
def test_selected_shared_locality_token_uses_project_identity(
    tmp_path: Path, duplicate_project: bool
) -> None:
    animal = next(
        x for x in build_species_support_matrix() if x.latin_name != "Homo sapiens"
    )
    sample: dict[str, object] = {
        "identity": {"stable_token": "sample-a"},
        "locality_identity": {"stable_token": "site-a"},
        "project_accession": "project-a",
        "inclusion_status": "site_curated",
    }
    localities: list[dict[str, object]] = [
        {"identity": {"stable_token": "site-a"}, "project_accessions": ["project-a"]},
        {
            "identity": {"stable_token": "site-a"},
            "project_accessions": ["project-a" if duplicate_project else "project-b"],
        },
    ]
    snapshot, _ = _snapshot(
        tmp_path, {animal.slug: [sample]}, {animal.slug: localities}
    )
    if duplicate_project:
        with pytest.raises(ValueError, match="ambiguous"):
            load_selected_animal_sample_lookup(snapshot)
    else:
        lookup, _ = load_selected_animal_sample_lookup(snapshot)
        assert "sample-a" in lookup


@pytest.mark.parametrize(
    ("sample_project", "locality_projects"),
    [(42, ["42"]), ("42", [42]), ("A", ["A", "  "]), (" ", ["A"])],
)
def test_selected_projects_require_nonblank_string_identities(
    tmp_path: Path, sample_project: object, locality_projects: list[object]
) -> None:
    animal = next(
        x for x in build_species_support_matrix() if x.latin_name != "Homo sapiens"
    )
    sample: dict[str, object] = {
        "identity": {"stable_token": "sample-a"},
        "locality_identity": {"stable_token": "site-a"},
        "project_accession": sample_project,
        "inclusion_status": "site_curated",
    }
    locality: dict[str, object] = {
        "identity": {"stable_token": "site-a"},
        "project_accessions": locality_projects,
    }
    snapshot, _ = _snapshot(
        tmp_path, {animal.slug: [sample]}, {animal.slug: [locality]}
    )
    with pytest.raises(ValueError, match="project.*invalid"):
        load_selected_animal_sample_lookup(snapshot)


@pytest.mark.parametrize(("project", "declared"), [("A", "A"), ("42", 42)])
def test_atlas_owner_selects_shared_locality_by_project(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, project: str, declared: object
) -> None:
    (tmp_path / "adna/species/example").mkdir(parents=True)
    localities = [
        {
            "identity": {"stable_token": "site"},
            "project_accessions": [value],
            "locality": "lake",
            "coordinates": {"latitude": 59.0, "longitude": 17.0},
        }
        for value in (declared, "B")
    ]
    sample = {
        "identity": {"stable_token": "sample"},
        "locality_identity": {"stable_token": "site"},
        "project_accession": project,
        "inclusion_status": "site_curated",
    }
    monkeypatch.setattr(
        atlas_service,
        "build_species_support_matrix",
        lambda: [SimpleNamespace(slug="example", latin_name="Example species")],
    )
    monkeypatch.setattr(atlas_service, "_load_locality_rows", lambda _: localities)
    monkeypatch.setattr(atlas_service, "_load_sample_rows", lambda _: [sample])
    for name in (
        "_load_coordinate_provenance_lookup",
        "_load_site_evidence_lookup",
        "_load_citation_lookup",
        "_load_review_lookup",
        "_load_project_animal_scope_lookup",
    ):
        monkeypatch.setattr(atlas_service, name, lambda _: {})
    monkeypatch.setattr(
        atlas_service,
        "_lookup_project_locality_row",
        lambda *a, **k: {"mapping_posture": "mappable_point"},
    )
    monkeypatch.setattr(
        atlas_service, "_assert_no_project_level_flattening", lambda **k: None
    )
    monkeypatch.setattr(
        atlas_service,
        "_project_sample_animal_scope_for",
        lambda *a, **k: "domesticated_core",
    )
    monkeypatch.setattr(
        atlas_service,
        "_resolve_sample_chronologies",
        lambda *a, **k: (SimpleNamespace(chronology="valid"),),
    )
    monkeypatch.setattr(
        atlas_service, "_atlas_chronology_supports_publication", lambda _: True
    )
    monkeypatch.setattr(
        atlas_service,
        "_build_evidence_row",
        lambda **k: SimpleNamespace(
            species_latin_name="Example species",
            nordic_inclusion=True,
            primary_project_accession=k["primary_project_accession"],
            site_record_id=k["site_record_id"],
        ),
    )
    rows = atlas_service.build_tracked_animal_atlas_evidence_rows(tmp_path)
    assert [row.primary_project_accession for row in rows] == [project]


def test_selected_lookup_keeps_held_bytes_and_ignores_later_species(
    tmp_path: Path,
) -> None:
    animal = next(
        x for x in build_species_support_matrix() if x.latin_name != "Homo sapiens"
    )
    original: dict[str, object] = {
        "identity": {"stable_token": "sample-a"},
        "value": "captured",
    }
    snapshot, species = _snapshot(tmp_path, {animal.slug: [original]})
    file = (
        tmp_path
        / "adna"
        / "species"
        / animal.slug
        / "normalized"
        / "sample_records.json"
    )
    file.write_text(json.dumps({"samples": [{**original, "value": "replaced"}]}))
    extra = (
        tmp_path
        / "adna"
        / "species"
        / "outside_capture"
        / "normalized"
        / "sample_records.json"
    )
    extra.parent.mkdir(parents=True)
    extra.write_text(json.dumps({"samples": [{"identity": {"stable_token": "other"}}]}))
    with use_animal_point_inputs(snapshot, tmp_path):
        selected, owners = load_selected_animal_sample_lookup(snapshot)
        assert selected["sample-a"]["value"] == "captured"
        assert set(selected) == {"sample-a"}
        assert owners == {"sample-a": species[animal.slug]}
        assert load_country_sample_lookup(tmp_path)["sample-a"]["value"] == "replaced"
        file.unlink()
        assert load_selected_animal_sample_lookup(snapshot)[0] == selected
        assert set(load_country_sample_lookup(tmp_path)) == {"other"}


def test_selected_lookup_refuses_duplicate_and_missing_owners(tmp_path: Path) -> None:
    animals = [
        x for x in build_species_support_matrix() if x.latin_name != "Homo sapiens"
    ][:2]
    sample: dict[str, object] = {"identity": {"stable_token": "sample-a"}}
    snapshot, _ = _snapshot(tmp_path, {x.slug: [sample] for x in animals})
    with pytest.raises(ValueError, match="duplicated"):
        load_selected_animal_sample_lookup(snapshot)
    for owners in ({}, {"sample-a": "other species"}):
        with pytest.raises(ValueError, match="ownership"):
            require_selected_sample_owners(
                [
                    {
                        "species_latin_name": animals[0].latin_name,
                        "sample_record_ids": ["sample-a"],
                    }
                ],
                owners,
                {},
            )
    with pytest.raises(ValueError, match="ownership"):
        require_selected_sample_owners(
            [{"species_latin_name": animals[0].latin_name, "sample_record_ids": []}],
            {},
            {},
        )


def test_selected_owners_require_literal_species_on_referenced_rows(
    tmp_path: Path,
) -> None:
    animal = next(
        x for x in build_species_support_matrix() if x.latin_name != "Homo sapiens"
    )
    required: dict[str, object] = {
        "identity": {"stable_token": "required"},
        "locality_identity": {"stable_token": "site-a"},
        "project_accession": "project-a",
        "species_latin_name": "Unrelated taxon",
        "inclusion_status": "site_curated",
    }
    blocked: dict[str, object] = {
        "identity": {"stable_token": "blocked"},
        "species_latin_name": "Unrelated taxon",
        "inclusion_status": "sample_context_blocked",
    }
    snapshot, _ = _snapshot(
        tmp_path,
        {animal.slug: [required, blocked]},
        {
            animal.slug: [
                {
                    "identity": {"stable_token": "site-a"},
                    "project_accessions": ["project-a"],
                }
            ]
        },
    )
    lookup, owners = load_selected_animal_sample_lookup(snapshot)
    locality: list[dict[str, object]] = [
        {"species_latin_name": animal.latin_name, "sample_record_ids": ["required"]}
    ]
    with pytest.raises(ValueError, match="species"):
        require_selected_sample_owners(locality, owners, lookup)
    lookup["required"]["species_latin_name"] = animal.latin_name
    require_selected_sample_owners(locality, owners, lookup)
    assert lookup["blocked"]["inclusion_status"] == "sample_context_blocked"
    locality[0]["sample_record_ids"] = ["blocked"]
    with pytest.raises(ValueError, match="blocked"):
        require_selected_sample_owners(locality, owners, lookup)


def test_selected_capture_must_be_active_for_the_matching_root(tmp_path: Path) -> None:
    animal = next(
        x for x in build_species_support_matrix() if x.latin_name != "Homo sapiens"
    )
    snapshot, _ = _snapshot(tmp_path, {animal.slug: []})
    with pytest.raises(ValueError, match="capture is not active"):
        service.build_country_animal_output_bundle(
            data_root=tmp_path,
            country="Sweden",
            version="test",
            generated_on="1970-01-01",
            _selected_sample_inputs=snapshot,
        )
    with (
        use_animal_point_inputs(snapshot, tmp_path),
        pytest.raises(ValueError, match="capture is not active"),
    ):
        service.build_country_animal_output_bundle(
            data_root=tmp_path / "other",
            country="Sweden",
            version="test",
            generated_on="1970-01-01",
            _selected_sample_inputs=snapshot,
        )
