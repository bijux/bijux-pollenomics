"""Select source-backed animal localities for atlas publication."""

from __future__ import annotations

from collections.abc import Iterable
import json
from pathlib import Path
from typing import cast

from ...species.definitions import build_species_support_matrix
from ...workflow.paths import adna_species_dir
from .accounting import (
    AtlasLocalityDecision,
    AtlasLocalityStage,
    CapturedAtlasLocalityAccounting,
)
from .chronology import (
    _atlas_chronology_supports_publication,
    _optional_float,
)
from .models import AnimalAtlasEvidenceRow
from .point_inputs import AnimalPointInputs, selected_point_inputs
from .row_factory import _build_evidence_row
from .sample_chronologies import _resolve_sample_chronologies
from .sample_support import (
    _atlas_admitted_sample_rows,
    _sample_locality_token,
    _sample_record_ids_for,
)
from .source_records import (
    _load_citation_lookup,
    _load_coordinate_provenance_lookup,
    _load_locality_rows,
    _load_project_animal_scope_lookup,
    _load_review_lookup,
    _load_sample_rows,
    _load_site_evidence_lookup,
    _lookup_project_locality_row,
)
from .validation import (
    _assert_no_project_level_flattening,
    _project_sample_animal_scope_for,
)


def build_tracked_animal_atlas_evidence_rows(
    data_root: Path,
) -> tuple[AnimalAtlasEvidenceRow, ...]:
    """Build the exact set of animal rows eligible for atlas point publication."""
    return _build_atlas_evidence_rows(data_root, None)


def build_captured_atlas_locality_accounting(
    data_root: Path, inputs: AnimalPointInputs
) -> CapturedAtlasLocalityAccounting:
    """Account selected locality occurrences under the active input lease.

    Outcomes describe the first atlas selection stage, not scientific error,
    source authentication, or completeness outside these selected inputs.
    """
    if (
        selected_point_inputs() is not inputs
        or Path(data_root).absolute() != inputs.context_root
    ):
        raise ValueError("animal point capture must be active for this root")
    sources: dict[str, str] = {}
    for slug, files in inputs.buffers.items():
        if files is None:
            sources[slug] = "species_absent"
            continue
        body = files["normalized/locality_summaries.json"]
        if body is None:
            sources[slug] = "file_absent"
            continue
        document = json.loads(body)
        if not isinstance(document, dict) or not isinstance(
            document.get("localities"), list
        ):
            raise ValueError("captured animal locality inventory is malformed")
        if any(not isinstance(row, dict) for row in document["localities"]):
            raise ValueError("captured animal locality row is malformed")
        sources[slug] = "present"
    decisions: list[AtlasLocalityDecision] = []
    rows = _build_atlas_evidence_rows(data_root, decisions)
    return CapturedAtlasLocalityAccounting.from_snapshot(
        rows, tuple(decisions), sources, inputs.identity()
    )


def _build_atlas_evidence_rows(
    data_root: Path, decisions: list[AtlasLocalityDecision] | None
) -> tuple[AnimalAtlasEvidenceRow, ...]:
    rows: list[AnimalAtlasEvidenceRow] = []
    species_dir = adna_species_dir(Path(data_root))
    captured = selected_point_inputs()
    if captured is not None and Path(data_root).absolute() != captured.context_root:
        raise ValueError("animal point capture requires its bound context")
    for species in build_species_support_matrix():
        if species.latin_name == "Homo sapiens":
            continue
        species_root = species_dir / species.slug
        if not (
            captured.species_present(species.slug)
            if captured is not None
            else species_root.is_dir()
        ):
            continue
        locality_rows = _load_locality_rows(species_root)
        sample_rows = _load_sample_rows(species_root)
        provenance_lookup = _load_coordinate_provenance_lookup(species_root)
        site_evidence_lookup = _load_site_evidence_lookup(species_root)
        citation_lookup = _load_citation_lookup(species_root)
        review_lookup = _load_review_lookup(species_root)
        project_scope_lookup = _load_project_animal_scope_lookup(species_root)
        for occurrence_index, locality in enumerate(locality_rows):

            def record(
                stage: AtlasLocalityStage,
                evidence_row_id: str | None = None,
                *,
                slug: str = species.slug,
                index: int = occurrence_index,
            ) -> None:
                if decisions is not None:
                    decisions.append(
                        AtlasLocalityDecision(slug, index, stage, evidence_row_id)
                    )

            project_accessions = tuple(
                str(item)
                for item in cast(
                    Iterable[object], locality.get("project_accessions", [])
                )
                if str(item).strip()
            )
            if not project_accessions:
                record("project_unavailable")
                continue
            primary_project_accession = project_accessions[0]
            site_identity = locality.get("identity", {})
            if not isinstance(site_identity, dict):
                record("locality_identity_unavailable")
                continue
            locality_label = str(
                locality.get("locality") or site_identity.get("locality_text", "")
            )
            provenance = _lookup_project_locality_row(
                provenance_lookup,
                project_accession=primary_project_accession,
                locality_text=locality_label,
            )
            if provenance is None:
                record("coordinate_provenance_unavailable")
                continue
            if str(provenance.get("mapping_posture", "")) != "mappable_point":
                record("coordinate_not_mappable")
                continue
            coordinates = locality.get("coordinates", {})
            if not isinstance(coordinates, dict):
                record("coordinates_unavailable")
                continue
            latitude = _optional_float(coordinates.get("latitude"))
            longitude = _optional_float(coordinates.get("longitude"))
            if latitude is None or longitude is None:
                record("coordinates_unavailable")
                continue
            site_record_id = str(site_identity.get("stable_token", "")).strip()
            if not site_record_id:
                record("locality_identity_unavailable")
                continue
            matched_sample_rows = _atlas_admitted_sample_rows(
                tuple(
                    row
                    for row in sample_rows
                    if str(row.get("project_accession", "")).strip()
                    in project_accessions
                    and _sample_locality_token(row) == site_record_id
                )
            )
            _assert_no_project_level_flattening(
                primary_project_accession=primary_project_accession,
                site_record_id=site_record_id,
                sample_rows=matched_sample_rows,
            )
            if not _sample_record_ids_for(matched_sample_rows):
                record("sample_ownership_unavailable")
                continue
            animal_scope = _project_sample_animal_scope_for(
                species_root,
                project_scope_lookup,
                project_accessions=project_accessions,
                sample_rows=matched_sample_rows,
            )
            if animal_scope is None:
                record("animal_scope_unavailable")
                continue
            supports = _resolve_sample_chronologies(locality, matched_sample_rows)
            if not any(
                _atlas_chronology_supports_publication(support.chronology)
                for support in supports
            ):
                record("sample_chronology_unsupported")
                continue
            site_evidence = _lookup_project_locality_row(
                site_evidence_lookup,
                project_accession=primary_project_accession,
                locality_text=locality_label,
            )
            if site_evidence is None:
                record("site_evidence_unavailable")
                continue
            rows.append(
                _build_evidence_row(
                    species_slug=species.slug,
                    locality=locality,
                    site_identity=site_identity,
                    coordinates=coordinates,
                    provenance=provenance,
                    site_evidence=site_evidence,
                    citation=citation_lookup.get(primary_project_accession, {}),
                    review=review_lookup.get(primary_project_accession, {}),
                    animal_scope=animal_scope,
                    project_accessions=project_accessions,
                    primary_project_accession=primary_project_accession,
                    site_record_id=site_record_id,
                    latitude=latitude,
                    longitude=longitude,
                    sample_rows=matched_sample_rows,
                )
            )
            if decisions is not None:
                record("admitted", rows[-1].evidence_row_id)
    rows.sort(
        key=lambda row: (
            row.species_latin_name,
            not row.nordic_inclusion,
            row.primary_project_accession,
            row.site_record_id,
        )
    )
    return tuple(rows)


build_tracked_animal_atlas_evidence_rows.__module__ = (
    "bijux_pollenomics.reporting.adna.atlas_evidence_rows.service"
)
