from __future__ import annotations

from dataclasses import replace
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


@pytest.mark.parametrize(
    ("withdrawn", "expected_note"),
    [
        ("", "Dated records in all three evidence classes"),
        ("human", "Mapped human localities lack admitted sample dates."),
        ("animal", "Mapped animal localities lack admitted sample dates."),
        ("context", "The context layer supplies no admitted date intervals."),
    ],
)
def test_evidence_writers_disclose_withdrawn_date_support(
    tmp_path: Path, withdrawn: str, expected_note: str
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
        if withdrawn != "human"
        else (),
    )
    animal = replace(
        animal,
        sample_chronologies=(
            (AdnaSampleChronologySupport(animal.sample_ids[0], dated_animal),)
            if withdrawn != "animal"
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
        if withdrawn != "context"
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
    assert any(expected_note in line for line in sheep["rationale"])
    markdown = render_atlas_evidence_surface_markdown(surface)
    sheep_line = next(
        line for line in markdown.splitlines() if line.startswith("| Ovis aries |")
    )
    assert f"| {sheep['interaction_posture']} |" in sheep_line
    assert expected_note in sheep_line
