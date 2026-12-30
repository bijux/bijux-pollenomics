"""Construct published animal-atlas rows from reconciled source records."""

from __future__ import annotations

from ....core.text import slugify
from ...domain.source_text import required_source_text, source_text_or_empty
from .chronology import _atlas_public_locality_chronology
from .locality_values import validated_locality_values
from .models import AnimalAtlasEvidenceRow
from .sample_chronologies import _resolve_sample_chronologies
from .sample_support import (
    _inclusion_notes_for,
    _inclusion_statuses_for,
    _sample_group_ids_for,
    _sample_record_ids_for,
    _source_native_taxonomy_for,
    _supplementary_sources_for,
)


def _build_evidence_row(
    *,
    species_slug: str,
    locality: dict[str, object],
    site_identity: dict[str, object],
    coordinates: dict[str, object],
    provenance: dict[str, object],
    site_evidence: dict[str, object],
    citation: dict[str, str],
    review: dict[str, str],
    animal_scope: str,
    project_accessions: tuple[str, ...],
    primary_project_accession: str,
    site_record_id: str,
    latitude: float,
    longitude: float,
    sample_rows: tuple[dict[str, object], ...],
) -> AnimalAtlasEvidenceRow:
    sample_ids, sample_count, inclusion, source_latitude, source_longitude = (
        validated_locality_values(locality)
    )
    if (latitude, longitude) != (source_latitude, source_longitude):
        raise ValueError("Atlas coordinates must match the locality source")
    required_source_text(site_record_id, "site_record_id")
    required_source_text(primary_project_accession, "primary_project_accession")
    required_source_text(species_slug, "species_slug")
    feature_token = slugify(site_record_id)
    evidence_token = slugify(
        f"{species_slug}:{primary_project_accession}:{site_record_id}"
    )
    paper_doi = source_text_or_empty(
        citation.get("paper_doi") or review.get("paper_doi", "")
    )
    (
        source_native_taxon_labels,
        source_native_tax_ids,
        source_native_scientific_names,
        taxon_alignment_statuses,
    ) = _source_native_taxonomy_for(sample_rows)
    supports = _resolve_sample_chronologies(locality, sample_rows)
    return AnimalAtlasEvidenceRow(
        feature_id=f"animal-atlas-feature:{feature_token}",
        evidence_row_id=f"animal-atlas-row:{evidence_token}",
        site_record_id=site_record_id,
        species_latin_name=required_source_text(
            locality.get("species_latin_name"), "species_latin_name"
        ),
        species_common_name=source_text_or_empty(
            locality.get("species_common_name", "")
        ),
        animal_scope=animal_scope,
        support_class=source_text_or_empty(
            review.get("support_class", "mapped_locality")
        ),
        support_note=source_text_or_empty(review.get("reason", "")),
        locality=source_text_or_empty(
            locality.get("locality") or site_identity.get("locality_text", "")
        ),
        political_entity=source_text_or_empty(
            locality.get("political_entity")
            or site_identity.get("political_entity", "")
        ),
        latitude=latitude,
        longitude=longitude,
        latitude_text=source_text_or_empty(coordinates.get("latitude_text", "")),
        longitude_text=source_text_or_empty(coordinates.get("longitude_text", "")),
        coordinate_basis=source_text_or_empty(provenance.get("coordinate_basis", "")),
        coordinate_confidence=source_text_or_empty(
            provenance.get("coordinate_confidence", "")
        ),
        geocoding_method=source_text_or_empty(provenance.get("geocoding_method", "")),
        geocoder_or_gazetteer=source_text_or_empty(
            provenance.get("geocoder_or_gazetteer", "")
        ),
        confidence_rationale=source_text_or_empty(
            provenance.get("confidence_rationale", "")
        ),
        original_place_text=source_text_or_empty(
            provenance.get("original_place_text", "")
        ),
        resolved_place_text=source_text_or_empty(
            provenance.get("resolved_place_text", "")
        ),
        coordinate_source_artifact_path=source_text_or_empty(
            provenance.get("source_artifact_path", "")
        ),
        coordinate_source_locator=source_text_or_empty(
            provenance.get("source_locator", "")
        ),
        coordinate_supplementary_source=source_text_or_empty(
            provenance.get("supplementary_source", "")
        ),
        coordinate_support_gap_note=source_text_or_empty(
            provenance.get("support_gap_note", "")
        ),
        chronology=_atlas_public_locality_chronology(locality.get("chronology", {})),
        project_accessions=project_accessions,
        primary_project_accession=primary_project_accession,
        sample_record_ids=_sample_record_ids_for(sample_rows),
        sample_chronologies=supports,
        sample_ids=sample_ids,
        sample_group_ids=_sample_group_ids_for(sample_rows),
        source_native_taxon_labels=source_native_taxon_labels,
        source_native_tax_ids=source_native_tax_ids,
        source_native_scientific_names=source_native_scientific_names,
        taxon_alignment_statuses=taxon_alignment_statuses,
        sample_count=sample_count,
        sample_namespace=source_text_or_empty(locality.get("sample_namespace", "")),
        inclusion_statuses=_inclusion_statuses_for(sample_rows),
        inclusion_notes=_inclusion_notes_for(sample_rows),
        paper_title=source_text_or_empty(
            citation.get("paper_title") or review.get("paper_title", "")
        ),
        paper_doi=paper_doi,
        publication_year=source_text_or_empty(citation.get("publication_year", "")),
        journal_title=source_text_or_empty(citation.get("journal_title", "")),
        paper_url=_paper_url_for(paper_doi),
        supplementary_sources=_supplementary_sources_for(
            sample_rows,
            provenance,
            site_evidence,
        ),
        source_artifact_path=source_text_or_empty(
            site_evidence.get("source_artifact_path", "")
        ),
        source_artifact_kind=source_text_or_empty(
            site_evidence.get("source_artifact_kind", "")
        ),
        source_locator=source_text_or_empty(site_evidence.get("source_locator", "")),
        source_support_status=source_text_or_empty(
            site_evidence.get("source_support_status", "")
        ),
        exact_source_text=source_text_or_empty(
            site_evidence.get("exact_source_text", "")
        ),
        nordic_inclusion=inclusion,
        nordic_inclusion_reason=source_text_or_empty(
            locality.get("nordic_inclusion_reason", "")
        ),
        interpretation_note=source_text_or_empty(
            locality.get("interpretation_note", "")
        ),
    )


def _paper_url_for(doi: str) -> str:
    return f"https://doi.org/{doi}" if doi else ""
