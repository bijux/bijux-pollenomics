"""Project locality aggregation and Nordic context posture."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import replace
from pathlib import Path

from bijux_pollenomics.adna.domain.models import (
    AdnaCoordinate,
    AdnaLocalityIdentity,
    AdnaLocalitySummary,
    AdnaSampleRecord,
)

from ...domain.models.localities import AdnaSampleChronologySupport
from ...projects.evidence.chronology import build_project_sample_chronology_rows
from ...projects.registry.context import AdnaProjectContext, resolve_project_context
from ...projects.registry.localities import build_species_project_locality_leads
from ...projects.registry.samples import (
    AdnaCuratedSampleRow,
    build_species_curated_sample_rows,
)
from ...sources.archive import (
    build_species_archive_projects,
)
from ...species.definitions import resolve_species_definition
from .cache_control import clear_normalization_source_caches
from .chronology import _aggregate_locality_chronology
from .models import AdnaNormalizationRefusal, AdnaProjectSummary
from .primitives import normalize_coordinate_resolution
from .samples import (
    _build_sample_records,
    _default_data_root,
    _locality_identity_token,
    _normalize_sample_label,
    _sample_record_is_admissible,
)
from .summary_validation import validate_project_summaries


def _is_nordic_locality(
    *,
    political_entity: str | None,
    locality_text: str,
    project_context: AdnaProjectContext,
) -> bool:
    entity = (political_entity or "").strip()
    if entity in {"Sweden", "Norway", "Finland", "Denmark", "Iceland"}:
        return True
    if entity == "Baltic Sea Region":
        return True
    locality = locality_text.casefold()
    if "svalbard" in locality:
        return True
    return getattr(project_context, "nordic_relevance", "") in {
        "nordic_relevant_mapped",
        "nordic_relevant_unmapped",
    }


def _nordic_locality_reason(
    *,
    political_entity: str | None,
    locality_text: str,
    project_context: AdnaProjectContext,
) -> str:
    if _is_nordic_locality(
        political_entity=political_entity,
        locality_text=locality_text,
        project_context=project_context,
    ):
        entity = (political_entity or "").strip()
        if entity in {"Sweden", "Norway", "Finland", "Denmark", "Iceland"}:
            return f"This locality falls inside the Nordic publication footprint through direct {entity} sample evidence."
        if entity == "Baltic Sea Region":
            return "This locality is retained for Nordic publication because the Baltic Sea Region bundle is explicitly assigned into Nordic country outputs."
        if "svalbard" in locality_text.casefold():
            return "This locality falls inside the Nordic publication footprint through direct Svalbard evidence."
    return project_context.nordic_relevance_reason


def build_species_project_locality_records(
    species_name: str,
    project_summaries: tuple[AdnaProjectSummary, ...],
    *,
    sample_records: tuple[AdnaSampleRecord, ...] | None = None,
    output_root: Path | None = None,
) -> tuple[tuple[AdnaLocalitySummary, ...], tuple[AdnaNormalizationRefusal, ...]]:
    """Build localities from the selected source root.

    Project summaries must be a nonduplicated subset of the governed catalog.
    Supplied records must match a fresh build by unique sample identity under
    the current chronology policy, regardless of order. Sources must remain
    stable during a build; this is not an atomic snapshot.
    """
    validate_project_summaries(species_name, project_summaries)
    clear_normalization_source_caches()
    data_root = _default_data_root() if output_root is None else Path(output_root)
    fresh_samples, _ = _build_sample_records(
        species_name, project_summaries, output_root=data_root
    )
    fresh_by_id = {record.master_id: record for record in fresh_samples}
    if len(fresh_by_id) != len(fresh_samples):
        raise ValueError("selected source root has duplicate sample identities")
    if sample_records is not None:
        supplied_by_id = {record.master_id: record for record in sample_records}
        if len(supplied_by_id) != len(sample_records) or supplied_by_id != fresh_by_id:
            raise ValueError("sample records do not match the selected source root")
    return _build_species_project_locality_records(
        species_name,
        project_summaries,
        sample_records=fresh_samples,
        output_root=data_root,
    )


def _build_species_project_locality_records(
    species_name: str,
    project_summaries: tuple[AdnaProjectSummary, ...],
    *,
    sample_records: tuple[AdnaSampleRecord, ...],
    output_root: Path | None = None,
) -> tuple[tuple[AdnaLocalitySummary, ...], tuple[AdnaNormalizationRefusal, ...]]:
    """Build localities from records prepared in the active source read."""
    data_root = _default_data_root() if output_root is None else Path(output_root)
    species = resolve_species_definition(species_name)
    project_index = {
        summary.project_accession: summary for summary in project_summaries
    }
    archive_index = {
        project.project_accession: project
        for project in build_species_archive_projects(species_name)
    }
    all_curated_sample_rows = build_species_curated_sample_rows(
        species_name, output_root=data_root
    )
    curated_sample_rows = tuple(
        row for row in all_curated_sample_rows if _sample_record_is_admissible(row)
    )
    nonfinal_locality_labels_by_project: dict[str, set[str]] = defaultdict(set)
    for row in all_curated_sample_rows:
        if not _sample_record_is_admissible(row) and row.site_label.strip():
            nonfinal_locality_labels_by_project[row.project_accession].add(
                _normalize_sample_label(row.site_label)
            )
    sample_rows_by_project: dict[str, list[AdnaCuratedSampleRow]] = defaultdict(list)
    for row in curated_sample_rows:
        sample_rows_by_project[row.project_accession].append(row)
    chronology_index = {
        project_accession: {
            chronology_row.repo_stable_sample_id: chronology_row
            for chronology_row in build_project_sample_chronology_rows(
                data_root,
                project_accession,
            )
        }
        for project_accession in project_index
    }
    sample_index = {sample.master_id: sample for sample in sample_records}
    locality_records: list[AdnaLocalitySummary] = []
    refusals: list[AdnaNormalizationRefusal] = []

    leads = build_species_project_locality_leads(
        tuple(project_index), output_root=data_root
    )
    covered_accessions = {lead.project_accession for lead in leads}

    for lead in leads:
        project = project_index.get(lead.project_accession)
        if project is None:
            continue
        if not lead.locality_text.strip():
            refusals.append(
                AdnaNormalizationRefusal(
                    schema_version="adna-normalization-refusal.v1",
                    species_latin_name=species.latin_name,
                    source_token=f"{lead.project_accession}:unresolved",
                    record_kind="locality_records",
                    reason="locality_text_not_evidenced",
                    detail=(
                        "The project evidence does not identify a locality for this "
                        "lead, so no normalized locality or sample membership is emitted."
                    ),
                )
            )
            continue
        project_context = resolve_project_context(archive_index[lead.project_accession])
        matched_sample_rows = [
            row
            for row in sample_rows_by_project.get(lead.project_accession, [])
            if _normalize_sample_label(row.site_label)
            == _normalize_sample_label(lead.locality_text)
            and _normalize_sample_label(row.political_entity or "")
            == _normalize_sample_label(lead.political_entity or "")
        ]
        if not matched_sample_rows:
            if _normalize_sample_label(
                lead.locality_text
            ) in nonfinal_locality_labels_by_project.get(lead.project_accession, set()):
                refusals.append(
                    AdnaNormalizationRefusal(
                        schema_version="adna-normalization-refusal.v1",
                        species_latin_name=species.latin_name,
                        source_token=f"{lead.project_accession}:{lead.locality_text}",
                        record_kind="locality_records",
                        reason="locality_depends_on_nonfinal_sample_identity",
                        detail=(
                            "This source-backed locality is retained in project evidence, "
                            "but it is refused from normalized locality summaries because "
                            "its only linked sample identity is not final."
                        ),
                    )
                )
                continue
            refusals.append(
                AdnaNormalizationRefusal(
                    schema_version="adna-normalization-refusal.v1",
                    species_latin_name=species.latin_name,
                    source_token=f"{lead.project_accession}:{lead.locality_text}",
                    record_kind="locality_records",
                    reason="locality_has_no_admitted_sample_identity",
                    detail=(
                        "The source-backed locality has no admitted sample identity "
                        "with the same locality, so project-wide sample membership is "
                        "not inferred."
                    ),
                )
            )
            continue
        coordinate_resolution = normalize_coordinate_resolution(
            latitude_text=lead.latitude_text,
            longitude_text=lead.longitude_text,
            geographic_basis=lead.coordinate_basis,
        )
        chronology = _aggregate_locality_chronology(
            sample_rows=tuple(matched_sample_rows),
            chronology_lookup=chronology_index.get(lead.project_accession, {}),
            fallback_text=lead.chronology_text,
            fallback_start_bp=lead.time_start_bp,
            fallback_end_bp=lead.time_end_bp,
            dating_basis=_locality_dating_basis(
                matched_sample_rows,
                fallback=(
                    project.chronology_basis or project.dating_basis or "unknown"
                ),
            ),
        )
        identity = AdnaLocalityIdentity(
            namespace=f"{species.slug}:project_locality",
            stable_token=_locality_identity_token(
                species=species,
                project_accession=lead.project_accession,
                locality_text=lead.locality_text,
                political_entity=lead.political_entity,
            ),
            locality_text=lead.locality_text,
            political_entity=lead.political_entity,
            source_anchor_tokens=(
                lead.project_accession,
                lead.latitude_text,
                lead.longitude_text,
            ),
        )
        locality_records.append(
            AdnaLocalitySummary(
                identity=identity,
                species_latin_name=project.species_latin_name,
                species_common_name=project.species_common_name,
                source_family=project.source_family,
                source_releases=(project.source_release,),
                record_modalities=(project.record_modality,),
                review_strengths=(project.review_strength,),
                provenance_qualities=(project.evidence_strength,),
                locality=lead.locality_text,
                coordinates=AdnaCoordinate(
                    latitude=coordinate_resolution.coordinate.latitude
                    if coordinate_resolution.coordinate is not None
                    else None,
                    longitude=coordinate_resolution.coordinate.longitude
                    if coordinate_resolution.coordinate is not None
                    else None,
                    latitude_text=lead.latitude_text,
                    longitude_text=lead.longitude_text,
                    confidence=coordinate_resolution.confidence,
                ),
                sample_count=len(matched_sample_rows),
                sample_ids=tuple(row.stable_sample_id for row in matched_sample_rows),
                datasets=(project.summary_token,),
                chronology=replace(
                    chronology,
                    dating_basis="locality_sample_coverage",
                    evidence_class="locality_sample_coverage_hull",
                    precision_posture="display_coverage_only",
                ),
                sample_chronologies=tuple(
                    AdnaSampleChronologySupport(
                        sample_id=row.stable_sample_id,
                        chronology=sample.chronology,
                        source_release=sample.source_release,
                        provenance_path=sample.chronology_provenance_path,
                        provenance_locator=sample.chronology_provenance_locator,
                        provenance_excerpt=sample.chronology_provenance_text,
                        provenance_kind=sample.chronology_provenance_kind,
                        chronology_strength=sample.chronology_strength,
                        normalization_status=sample.chronology_normalization_status,
                        conflict_note=sample.chronology_conflict_note,
                    )
                    for row in matched_sample_rows
                    if (sample := sample_index.get(row.stable_sample_id)) is not None
                ),
                sample_namespace=f"{species.slug}:sample_locality",
                project_accessions=(lead.project_accession,),
                original_location_text=lead.locality_text,
                nordic_inclusion=_is_nordic_locality(
                    political_entity=lead.political_entity,
                    locality_text=lead.locality_text,
                    project_context=project_context,
                ),
                nordic_inclusion_reason=_nordic_locality_reason(
                    political_entity=lead.political_entity,
                    locality_text=lead.locality_text,
                    project_context=project_context,
                ),
                interpretation_note=lead.interpretation_note,
            )
        )

    for project in project_summaries:
        if project.project_accession in covered_accessions:
            continue
        refusals.append(
            AdnaNormalizationRefusal(
                schema_version="adna-normalization-refusal.v1",
                species_latin_name=species.latin_name,
                source_token=project.project_accession,
                record_kind="locality_records",
                reason="locality_lead_not_yet_curated",
                detail=(
                    "This project already ships project-level interpretation, but a defensible locality lead "
                    "has not yet been curated into the species-owned locality artifact."
                ),
            )
        )

    locality_records.sort(
        key=lambda item: (
            item.project_accessions[0]
            if item.project_accessions
            else item.locality_token,
            item.locality_token,
        )
    )
    refusals.sort(key=lambda item: item.source_token)
    return tuple(locality_records), tuple(refusals)


def _locality_dating_basis(
    sample_rows: list[AdnaCuratedSampleRow],
    *,
    fallback: str,
) -> str:
    admitted_bases = {
        row.dating_basis.strip()
        for row in sample_rows
        if row.time_start_bp is not None
        and row.time_end_bp is not None
        and row.dating_basis.strip() not in {"", "unknown"}
    }
    if len(admitted_bases) == 1:
        return next(iter(admitted_bases))
    if admitted_bases == {"archaeological_context", "radiocarbon"}:
        return "mixed_radiocarbon_and_archaeological_context"
    if len(admitted_bases) > 1:
        return fallback if fallback.startswith("mixed_") else "mixed_dating_basis"
    return fallback
