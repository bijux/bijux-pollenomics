from __future__ import annotations

from dataclasses import replace
from itertools import combinations
import json
from pathlib import Path

import pytest

from bijux_pollenomics.adna import AdnaChronology, AdnaCoordinate, AdnaLocalityIdentity
from bijux_pollenomics.adna.domain.models import AdnaLocalitySummary
from bijux_pollenomics.adna.domain.models.occurrence_support import (
    AdnaSampleChronologySupport,
)
from bijux_pollenomics.collection.contracts.models import ContextPointRecord
from bijux_pollenomics.evidence import (
    build_atlas_evidence_surface,
    render_atlas_evidence_surface_markdown,
    write_atlas_evidence_surface_json,
)


def test_atlas_evidence_surface_keeps_nonhuman_species_contextual_or_refused() -> None:
    surface = build_atlas_evidence_surface(
        countries=("Sweden", "Norway"),
        human_localities=(build_human_locality(country="Sweden"),),
        animal_localities=(build_animal_locality(country="Sweden"),),
        context_points=(build_context_point(layer_key="neotoma-pollen"),),
    )

    rows = {row.species_latin_name: row for row in surface.species_rows}

    assert rows["Homo sapiens"].contribution_role == "direct"
    assert rows["Ovis aries"].contribution_role == "direct"
    assert rows["Bos taurus"].interaction_posture == "decreases_confidence"
    assert rows["Gallus gallus domesticus"].contribution_role == "too_weak"


def test_country_profiles_record_mapped_animal_direct_evidence_with_caution() -> None:
    surface = build_atlas_evidence_surface(
        countries=("Sweden",),
        human_localities=(build_human_locality(country="Sweden"),),
        animal_localities=(build_animal_locality(country="Sweden"),),
        context_points=(build_context_point(layer_key="landclim-sites"),),
    )

    profile = surface.country_profiles[0]

    assert profile.evidence_posture == "human_direct_plus_mapped_animal_direct"
    assert profile.mapped_animal_locality_count == 1
    assert "Ovis aries" in profile.mapped_animal_direct_species
    assert (
        "Mapped animal localities can now appear in the atlas" in profile.caution_note
    )


def test_mapped_animal_and_context_do_not_imply_human_support() -> None:
    surface = build_atlas_evidence_surface(
        countries=("Sweden",),
        human_localities=(),
        animal_localities=(build_animal_locality(country="Sweden"),),
        context_points=(build_context_point(layer_key="neotoma-pollen"),),
    )
    sheep = next(
        row for row in surface.species_rows if row.species_latin_name == "Ovis aries"
    )
    assert sheep.mapped_direct_record_count == 1
    assert sheep.interaction_posture == "suggestive_only"
    assert any("No mapped Homo sapiens" in line for line in sheep.rationale)


def test_atlas_evidence_surface_markdown_makes_refusals_explicit() -> None:
    surface = build_atlas_evidence_surface(
        countries=("Sweden",),
        human_localities=(build_human_locality(country="Sweden"),),
        context_points=(),
    )

    markdown = render_atlas_evidence_surface_markdown(surface)

    assert "# Atlas Evidence Surface" in markdown
    assert "mapped_animal_geography_requires_caution" in markdown
    assert "Country Evidence Profiles" in markdown


def build_human_locality(*, country: str) -> AdnaLocalitySummary:
    return AdnaLocalitySummary(
        identity=AdnaLocalityIdentity(
            namespace="aadr-locality",
            stable_token="homo-sapiens:uppsala",
            locality_text="Uppsala",
            political_entity=country,
            source_anchor_tokens=("SE1",),
        ),
        species_latin_name="Homo sapiens",
        species_common_name="human",
        source_family="AADR",
        source_releases=("v66",),
        record_modalities=("metadata_only",),
        review_strengths=("published_release",),
        provenance_qualities=("curated_release",),
        locality="Uppsala",
        coordinates=AdnaCoordinate(
            latitude=59.8586,
            longitude=17.6389,
            latitude_text="59.8586",
            longitude_text="17.6389",
            confidence="exact",
        ),
        sample_count=2,
        sample_ids=("SE1", "SE2"),
        datasets=("1240k", "ho"),
        chronology=AdnaChronology(
            original_text="2450-2550 BP",
            time_start_bp=2450,
            time_end_bp=2550,
            time_mean_bp=2500,
            dating_basis="bp_window",
        ),
        sample_namespace="aadr-sample",
    )


def build_context_point(*, layer_key: str) -> ContextPointRecord:
    return ContextPointRecord(
        source="Context",
        layer_key=layer_key,
        layer_label=layer_key,
        category="environment",
        country="Sweden",
        record_id="ctx-1",
        name="Context 1",
        latitude=59.9,
        longitude=17.7,
        geometry_type="Point",
        subtitle="environment",
        description="Context point",
        source_url="https://example.org/context",
        record_count=1,
        popup_rows=(),
        time_start_bp=2400,
        time_end_bp=2600,
        time_mean_bp=2500,
        time_label="2400-2600 BP",
    )


def build_animal_locality(*, country: str) -> AdnaLocalitySummary:
    return AdnaLocalitySummary(
        identity=AdnaLocalityIdentity(
            namespace="animal-locality",
            stable_token="ovis-aries:baltic",
            locality_text="Baltic sheep lead",
            political_entity=country,
            source_anchor_tokens=("PRJEB59481",),
        ),
        species_latin_name="Ovis aries",
        species_common_name="sheep",
        source_family="ENA",
        source_releases=("tracked",),
        record_modalities=("metadata_only",),
        review_strengths=("paper_pinned",),
        provenance_qualities=("tracked_curated",),
        locality="Baltic sheep lead",
        coordinates=AdnaCoordinate(
            latitude=59.4,
            longitude=18.1,
            latitude_text="59.4",
            longitude_text="18.1",
            confidence="approximate",
        ),
        sample_count=1,
        sample_ids=("PRJEB59481:lead",),
        datasets=("animal-adna",),
        chronology=AdnaChronology(
            original_text="1200-1600 BP",
            time_start_bp=1200,
            time_end_bp=1600,
            time_mean_bp=1400,
            dating_basis="bp_window",
        ),
        sample_namespace="animal-locality",
        project_accessions=("PRJEB59481",),
        original_location_text="Baltic Sea Region",
        nordic_inclusion=True,
        nordic_inclusion_reason="Baltic Sea Region lead retained as Nordic-relevant sheep evidence.",
        interpretation_note="Regional mapped sheep lead with approximate coordinates.",
    )


_DATE_WITHDRAWAL_NOTES = {
    "human": "Mapped human localities lack admitted sample dates.",
    "animal": "Mapped animal localities lack admitted sample dates.",
    "context": "The context layer supplies no admitted date intervals.",
}
_DATED_COMPARISON_NOTE = "Dated records in all three evidence classes"


@pytest.mark.parametrize(
    "withdrawn",
    [
        names
        for size in range(len(_DATE_WITHDRAWAL_NOTES) + 1)
        for names in combinations(_DATE_WITHDRAWAL_NOTES, size)
    ],
)
def test_evidence_writers_disclose_withdrawn_date_support(
    tmp_path: Path, withdrawn: tuple[str, ...]
) -> None:
    human = build_human_locality(country="Sweden")
    animal = build_animal_locality(country="Sweden")
    point = build_context_point(layer_key="controlled-dated-record")
    dated_human = replace(human.chronology, precision_posture="sample_precise_interval")
    dated_animal = replace(
        animal.chronology, precision_posture="sample_precise_interval"
    )
    human = replace(
        human,
        sample_chronologies=tuple(
            AdnaSampleChronologySupport(sample_id, dated_human)
            for sample_id in human.sample_ids
        )
        if "human" not in withdrawn
        else (),
    )
    animal = replace(
        animal,
        sample_chronologies=(
            (AdnaSampleChronologySupport(animal.sample_ids[0], dated_animal),)
            if "animal" not in withdrawn
            else ()
        ),
    )
    point = replace(
        point,
        temporal_semantics={
            "comparability_posture": "numeric_interval",
            "time_start_bp": point.time_start_bp,
            "time_end_bp": point.time_end_bp,
        }
        if "context" not in withdrawn
        else None,
    )
    surface = build_atlas_evidence_surface(
        countries=("Sweden",),
        human_localities=(human,),
        animal_localities=(animal,),
        context_points=(point,),
    )
    output = tmp_path / "evidence.json"
    write_atlas_evidence_surface_json(output, surface)
    rows = json.loads(output.read_text(encoding="utf-8"))["species_rows"]
    sheep = next(row for row in rows if row["species_latin_name"] == "Ovis aries")
    assert sheep["mapped_direct_record_count"] == 1
    assert sheep["interaction_posture"] == (
        "suggestive_only" if withdrawn else "increases_confidence"
    )
    markdown = render_atlas_evidence_surface_markdown(surface)
    sheep_line = next(
        line for line in markdown.splitlines() if line.startswith("| Ovis aries |")
    )
    assert f"| {sheep['interaction_posture']} |" in sheep_line
    for name, note in _DATE_WITHDRAWAL_NOTES.items():
        assert (note in sheep["rationale"]) == (name in withdrawn)
        assert (note in sheep_line) == (name in withdrawn)
    assert any(_DATED_COMPARISON_NOTE in line for line in sheep["rationale"]) == (
        not withdrawn
    )
    assert (_DATED_COMPARISON_NOTE in sheep_line) == (not withdrawn)


def test_sample_only_evidence_remains_direct_without_mapped_support() -> None:
    surface = build_atlas_evidence_surface(
        countries=("Sweden",),
        human_localities=(),
        animal_localities=(),
        context_points=(),
    )
    by_species = {row.species_latin_name: row for row in surface.species_rows}
    human = by_species["Homo sapiens"]
    sample_only = [
        row for row in by_species.values() if row.contribution_role == "direct"
    ]
    assert human.mapped_direct_record_count == 0
    assert human.interaction_posture == "refused"
    assert sample_only
    for row in sample_only:
        assert row.mapped_direct_record_count == 0
        assert row.interaction_posture in {"suggestive_only", "decreases_confidence"}
        assert "no mapped locality rows" in row.rationale[0]
    assert "sample-level evidence" in surface.north_star_boundary
    assert (
        "Mapped locality counts describe the supplied locality rows"
        in surface.north_star_boundary
    )


def test_animal_layers_distinguish_sample_only_and_mapped_species() -> None:
    from types import SimpleNamespace
    from typing import Any, cast

    from bijux_pollenomics.evidence.surfaces.layers import _build_atlas_layers

    # A direct species row may be supported solely by samples without any
    # supplied mapped locality; it must not make the layer itself mapped.
    sample_only = cast(
        Any,
        SimpleNamespace(
            species_latin_name="Ovis aries",
            contribution_role="direct",
            product_role="domesticated_core",
        ),
    )
    comparator = cast(
        Any,
        SimpleNamespace(
            species_latin_name="Equus ferus",
            contribution_role="direct",
            product_role="comparator",
        ),
    )
    empty = _build_atlas_layers(
        human_localities=(),
        animal_localities=(),
        context_points=(),
        nonhuman_rows=(sample_only, comparator),
    )
    layers = {layer.layer_key: layer for layer in empty}
    for key in ("animal_domesticated_direct", "animal_comparator_direct"):
        assert layers[key].feature_count == 0
        assert not layers[key].mapped
        assert layers[key].layer_role == "unavailable"
        assert layers[key].species_scope == ()
        assert layers[key].evidence_posture == "no_mapped_locality_evidence"
        assert "No " in layers[key].rationale[0]
        assert layers[key].as_dict()["mapped"] is False

    unmapped_goat = cast(
        Any,
        SimpleNamespace(
            species_latin_name="Capra hircus",
            contribution_role="direct",
            product_role="domesticated_core",
        ),
    )
    sheep = build_animal_locality(country="Sweden")
    horse = replace(sheep, species_latin_name="Equus ferus")
    populated = _build_atlas_layers(
        human_localities=(),
        animal_localities=(sheep, horse),
        context_points=(),
        nonhuman_rows=(sample_only, comparator, unmapped_goat),
    )
    layers = {layer.layer_key: layer for layer in populated}
    assert layers["animal_domesticated_direct"].mapped
    assert layers["animal_domesticated_direct"].feature_count == 1
    assert layers["animal_domesticated_direct"].species_scope == ("Ovis aries",)
    assert layers["animal_comparator_direct"].mapped
    assert layers["animal_comparator_direct"].feature_count == 1
    assert layers["animal_comparator_direct"].species_scope == ("Equus ferus",)


def test_empty_animal_layers_are_unmapped_in_public_json(tmp_path: Path) -> None:
    surface = build_atlas_evidence_surface(
        countries=("Sweden",),
        human_localities=(),
        animal_localities=(),
        context_points=(),
        include_tracked_nonhuman_review=False,
    )
    output = tmp_path / "surface.json"
    write_atlas_evidence_surface_json(output, surface)
    payload = json.loads(output.read_text(encoding="utf-8"))
    layers = {layer["layer_key"]: layer for layer in payload["layers"]}
    for key in ("animal_domesticated_direct", "animal_comparator_direct"):
        assert layers[key]["feature_count"] == 0
        assert layers[key]["mapped"] is False
        assert layers[key]["evidence_posture"] == "no_mapped_locality_evidence"
        assert layers[key]["species_scope"] == []
