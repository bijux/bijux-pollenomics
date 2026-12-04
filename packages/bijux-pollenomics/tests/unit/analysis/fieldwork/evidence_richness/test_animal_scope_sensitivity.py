"""Scope sensitivity uses existing scoring without publishing source details."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from functools import lru_cache
from hashlib import sha256
import json
import os
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.adna.governance.atlas_candidates.accounting import (
    CapturedAtlasLocalityAccounting,
)
from bijux_pollenomics.adna.governance.atlas_candidates.point_inputs import (
    ANIMAL_POINT_PATHS,
)
from bijux_pollenomics.adna.species.definitions import build_species_support_matrix
from bijux_pollenomics.analysis.fieldwork.evidence_richness.service import animal_scope
from bijux_pollenomics.analysis.fieldwork.evidence_richness.service.animal_scope import (
    score_animal_scope_sensitivity,
)
from bijux_pollenomics.analysis.fieldwork.evidence_richness.temporal import (
    _extract_animal_points,
)
from bijux_pollenomics.reporting.adna.country_outputs.models import (
    CountryAnimalOutputBundle,
)
from bijux_pollenomics.reporting.adna.country_outputs.service import (
    build_country_animal_output_bundle,
    build_selected_country_animal_output_bundle,
)

from ..lake_fieldwork_preparation.support import _candidate


@lru_cache
def _inventory(root: Path) -> dict[str, dict[str, str | None] | None]:
    result: dict[str, dict[str, str | None] | None] = {}
    for species in build_species_support_matrix():
        if species.latin_name == "Homo sapiens":
            continue
        directory = root / "adna" / "species" / species.slug
        if not directory.is_dir():
            result[species.slug] = None
            continue
        result[species.slug] = {
            name: sha256((directory / name).read_bytes()).hexdigest()
            if (directory / name).is_file()
            else None
            for name in ANIMAL_POINT_PATHS
        }
    return result


def _bundle() -> CountryAnimalOutputBundle:
    root = Path(os.environ.get("BIJUX_TEST_DATA_ROOT", "data"))
    if not root.joinpath("adna/species").is_dir():
        pytest.skip("retained animal source data is unavailable")
    return build_country_animal_output_bundle(
        data_root=root, country="Sweden", version="test", generated_on="1970-01-01"
    )


def _replace_selected_country_bundle(
    monkeypatch: pytest.MonkeyPatch, bundle: CountryAnimalOutputBundle
) -> None:
    original = build_selected_country_animal_output_bundle

    def replacement(
        **kwargs: Any,
    ) -> tuple[CountryAnimalOutputBundle, CapturedAtlasLocalityAccounting]:
        _, accounting = original(**kwargs)
        return bundle, accounting

    monkeypatch.setattr(
        animal_scope, "build_selected_country_animal_output_bundle", replacement
    )


def _run(
    bundle: CountryAnimalOutputBundle,
    latitude: float = 55.485801,
    longitude: float = 13.354724,
    source_root: Path | None = None,
    inventory: dict[str, dict[str, str | None] | None] | None = None,
) -> dict[str, Any]:
    candidate = _candidate(
        lake_name="controlled",
        lake_label="controlled",
        latitude=latitude,
        longitude=longitude,
        ambiguity_flags=(),
        direct_pollen_source_count=0,
    )
    return score_animal_scope_sensitivity(
        candidates=(candidate,),
        radii_km=(20,),
        animal_bundle=bundle,
        source_data_root=source_root
        or Path(os.environ.get("BIJUX_TEST_DATA_ROOT", "data")),
        point_input_inventory=inventory
        if inventory is not None
        else _inventory(Path(os.environ.get("BIJUX_TEST_DATA_ROOT", "data"))),
        human_points=(),
        sead_points=(),
        raa_cells=(),
        raa_density_admitted=False,
        pollen_points=(),
    )


def test_absent_source_root_is_refused_even_for_empty_bundle(tmp_path: Path) -> None:
    absent = tmp_path / "missing"
    empty = build_country_animal_output_bundle(
        data_root=absent, country="Sweden", version="test", generated_on="1970-01-01"
    )
    with pytest.raises(ValueError):
        _run(empty, source_root=absent)


def test_explicit_selected_empty_inventory_is_not_an_unavailable_root(
    tmp_path: Path,
) -> None:
    (tmp_path / "adna" / "species").mkdir(parents=True)
    empty = build_country_animal_output_bundle(
        data_root=tmp_path, country="Sweden", version="test", generated_on="1970-01-01"
    )
    result = _run(empty, source_root=tmp_path, inventory=_inventory(tmp_path))
    assert (
        result["source_inventory"]["posture"]
        == "caller_declared_selected_point_inputs_only"
    )
    assert result["source_inventory"]["species_present"] == 0
    assert result["source_inventory"]["species_absent"] > 0


def test_incomplete_or_missing_declared_species_is_refused(tmp_path: Path) -> None:
    original = _bundle()
    root = Path(os.environ.get("BIJUX_TEST_DATA_ROOT", "data"))
    expected = _inventory(root)
    incomplete = dict(expected)
    incomplete.pop(next(iter(incomplete)))
    with pytest.raises(ValueError):
        _run(original, inventory=incomplete)
    (tmp_path / "adna" / "species").mkdir(parents=True)
    with pytest.raises(ValueError):
        _run(original, source_root=tmp_path, inventory=expected)


def test_missing_or_changed_declared_point_file_is_refused(tmp_path: Path) -> None:
    species_root = tmp_path / "adna" / "species"
    species_root.mkdir(parents=True)
    expected = _inventory(tmp_path).copy()
    slug = next(iter(expected))
    (species_root / slug / "normalized").mkdir(parents=True)
    files: dict[str, str | None] = dict.fromkeys(ANIMAL_POINT_PATHS)
    files["normalized/sample_records.json"] = "0" * 64
    expected[slug] = files
    empty = build_country_animal_output_bundle(
        data_root=tmp_path, country="Sweden", version="test", generated_on="1970-01-01"
    )
    with pytest.raises(ValueError):
        _run(empty, source_root=tmp_path, inventory=expected)
    (species_root / slug / "normalized" / "sample_records.json").write_text("{}")
    with pytest.raises(ValueError):
        _run(empty, source_root=tmp_path, inventory=expected)


def test_real_wild_scope_changes_existing_score_without_source_excerpts() -> None:
    result = _run(_bundle())
    assert result["scope_counts"] == {
        "domesticated_core": {"localities": 1, "samples": 3, "numeric_samples": 2},
        "wild_or_progenitor_context": {
            "localities": 2,
            "samples": 2,
            "numeric_samples": 2,
        },
        "unknown": {"localities": 0, "samples": 0, "numeric_samples": 0},
        "comparator": {"localities": 0, "samples": 0, "numeric_samples": 0},
    }
    assert result["historical_input"][0]["bands"][0]["score"] == 0.1908
    assert result["all_scopes"][0]["bands"][0]["score"] == 0.1908
    assert result["domesticated_only"][0]["bands"][0]["score"] == 0.1468
    serialized = json.dumps(result)
    assert "Nevishög" not in serialized
    scrubbed = deepcopy(result)
    del scrubbed["atlas_locality_accounting"]["first_decision_counts"][
        "coordinate_provenance_unavailable"
    ]
    assert "provenance" not in json.dumps(scrubbed)
    assert "SAMEA" not in serialized


def test_missing_scope_is_held_and_support_drift_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle = _bundle()
    localities = list(bundle.localities)
    fieldwork = list(bundle.fieldwork_localities)
    localities[0] = dict(localities[0], animal_scope=None)
    fieldwork[0] = dict(fieldwork[0], animal_scope=None)
    changed = replace(
        bundle, localities=tuple(localities), fieldwork_localities=tuple(fieldwork)
    )
    _replace_selected_country_bundle(monkeypatch, changed)
    assert _run(changed)["scope_counts"]["unknown"]["localities"] == 1
    bad = dict(fieldwork[0], sample_ids=["forged"])
    bad_bundle = replace(changed, fieldwork_localities=(bad, *fieldwork[1:]))
    with pytest.raises(ValueError):
        _run(bad_bundle)


def test_coherent_forged_sample_ids_do_not_match_original_source() -> None:
    bundle = _bundle()
    enriched = list(bundle.fieldwork_localities)
    row = enriched[0]
    supports = row["sample_chronologies"]
    assert isinstance(supports, list)
    forged = [dict(s, sample_id=f"FORGED-{i}") for i, s in enumerate(supports)]
    enriched[0] = dict(
        row, sample_ids=[s["sample_id"] for s in forged], sample_chronologies=forged
    )
    with pytest.raises(ValueError):
        _run(replace(bundle, fieldwork_localities=tuple(enriched)))


def test_forged_scope_in_both_views_does_not_match_original_source() -> None:
    bundle = _bundle()
    originals = list(bundle.localities)
    enriched = list(bundle.fieldwork_localities)
    originals[0] = dict(originals[0], animal_scope="domesticated_core")
    enriched[0] = dict(enriched[0], animal_scope="domesticated_core")
    with pytest.raises(ValueError):
        _run(
            replace(
                bundle,
                localities=tuple(originals),
                fieldwork_localities=tuple(enriched),
            )
        )


def test_changed_published_sample_row_does_not_match_original_source() -> None:
    bundle = _bundle()
    rows = list(bundle.sample_rows)
    rows[0] = dict(rows[0], animal_scope="forged")
    with pytest.raises(ValueError):
        _run(replace(bundle, sample_rows=tuple(rows)))


def test_comparator_is_not_unknown_or_domestic(monkeypatch: pytest.MonkeyPatch) -> None:
    bundle = _bundle()
    originals = list(bundle.localities)
    fieldwork = list(bundle.fieldwork_localities)
    originals[0] = dict(originals[0], animal_scope="comparator")
    fieldwork[0] = dict(fieldwork[0], animal_scope="comparator")
    changed = replace(
        bundle, localities=tuple(originals), fieldwork_localities=tuple(fieldwork)
    )
    _replace_selected_country_bundle(monkeypatch, changed)
    result = _run(changed)
    assert result["scope_counts"]["comparator"]["localities"] == 1
    assert result["scope_counts"]["unknown"]["localities"] == 0


@pytest.mark.parametrize(
    "latitude,longitude",
    [(91.0, 0.0), (-91.0, 0.0), (0.0, 181.0), (0.0, -181.0), (float("nan"), 0.0)],
)
def test_invalid_candidate_coordinates_are_refused(
    latitude: float, longitude: float
) -> None:
    with pytest.raises(ValueError):
        _run(_bundle(), latitude, longitude)


def test_scope_comparison_uses_enriched_chronology_in_both_scenarios(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    numeric_counts: list[int] = []

    def observe(localities: Any) -> Any:
        points = _extract_animal_points(localities)
        numeric_counts.append(sum(p.time_start_bp is not None for p in points))
        return points

    monkeypatch.setattr(animal_scope, "_extract_animal_points", observe)
    _run(_bundle())
    # Historical rows omit owned supports; both scope scenarios retain them.
    assert numeric_counts == [0, 4, 2]


@pytest.mark.parametrize(
    "damage", ["duplicate", "missing", "changed", "repeated_owner"]
)
def test_source_population_and_ownership_drift_is_refused(
    damage: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    bundle = _bundle()
    originals = list(bundle.localities)
    fieldwork = list(bundle.fieldwork_localities)
    if damage == "duplicate":
        originals.append(originals[0])
        fieldwork.append(fieldwork[0])
    elif damage == "missing":
        fieldwork[0] = {
            k: v for k, v in fieldwork[0].items() if k != "sample_chronologies"
        }
    elif damage == "changed":
        fieldwork[0] = dict(fieldwork[0], latitude=0.0)
    else:
        fieldwork[1] = dict(
            fieldwork[1],
            sample_ids=fieldwork[0]["sample_ids"],
            sample_chronologies=fieldwork[0]["sample_chronologies"],
            sample_count=fieldwork[0]["sample_count"],
        )
        originals[1] = dict(originals[1], sample_count=fieldwork[0]["sample_count"])
    changed = replace(
        bundle, localities=tuple(originals), fieldwork_localities=tuple(fieldwork)
    )
    _replace_selected_country_bundle(monkeypatch, changed)
    with pytest.raises(ValueError):
        _run(changed)
