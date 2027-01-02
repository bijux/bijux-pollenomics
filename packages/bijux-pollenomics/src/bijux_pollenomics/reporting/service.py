"""Coordinate country reports, Atlas bundles, and published report outputs."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from datetime import date
from pathlib import Path
from typing import TypedDict

from bijux_pollenomics.adna.governance.atlas_candidates.point_inputs import (
    AnimalPointInputs,
)
from bijux_pollenomics.reporting.adna.sample_chronology_context.captured_inputs import (
    AnimalChronologyInputs,
)
from bijux_pollenomics.reporting.context.points.fieldwork_inputs import (
    FieldworkMediaInputs,
)

from ..adna import (
    AdnaSampleQuery,
    build_homo_sapiens_runtime_manifest_for_version_dir,
    load_species_samples,
    resolve_species_definition,
    summarize_sample_localities,
)
from ..adna.sources.library import build_project_registry, refresh_source_library
from ..adna.species.homo_sapiens.map_snapshot import AadrMapSnapshot
from ..adna.species.tracked_data import materialize_tracked_species_adna
from ..adna.species.tracked_data.governance import (
    _materialize_cross_species_adna_artifacts,
)
from ..adna.species.tracked_species import TRACKED_ADNA_SPECIES
from ..config import DEFAULT_ATLAS_SLUG, DEFAULT_ATLAS_TITLE
from .adna.atlas_evidence_rows import build_tracked_animal_atlas_evidence_rows
from .adna.materialization import materialize_animal_publication_artifacts
from .bundles.atlas_bundle import publish_multi_country_map_bundle
from .bundles.country_bundle import publish_country_report_bundle
from .bundles.country_selection import normalize_requested_countries
from .bundles.map_inputs import load_multi_country_map_inputs
from .bundles.paths import build_atlas_bundle_paths
from .bundles.published_reports import (
    publish_published_reports_tree,
    validate_animal_map_inputs,
    validate_animal_map_output,
    verify_animal_map_source,
)
from .bundles.staging import (
    publish_into_staging_dir,
    retain_existing_report_files,
)
from .bundles.summary_builders import (
    build_country_report_summary,
    build_multi_country_map_summary,
    build_published_reports_summary,
)
from .bundles.sweden_lake_inputs import SwedenLakeInputs
from .context import build_context_layers
from .context.nordic_point_inputs import NordicPointInputs
from .context.nordic_polygon_inputs import NordicPolygonInputs
from .context.raa_staging import validate_pinned_raa_publication
from .geography import GeographicScope, infer_publication_scope
from .map_document.evidence_projection import HistoricalChronologyRequest
from .map_document.evidence_projection.sead.site_custody import (
    validate_staged_site_copy,
)
from .map_document.render import write_static_map_document
from .map_document.source_resources import AtlasResourceCatalogueInput
from .models import (
    AnimalFoundationRefreshReport,
    CountryReport,
    MultiCountryMapReport,
    PublishedReportsReport,
)
from .presentation import publish_report_portal
from .presentation.text import slugify
from .rendering import (
    build_samples_geojson,
    copy_map_assets,
    render_multi_country_map_markdown,
    render_sample_markdown,
    render_summary_markdown,
    write_localities_csv,
    write_samples_csv,
    write_samples_geojson,
    write_summary_json,
)
from .review.sustainability_outputs import (
    publish_repository_output_sustainability_review,
)


class _SourceResourceOptions(TypedDict, total=False):
    source_resource_catalogue: AtlasResourceCatalogueInput


class _PublishedReportOptions(_SourceResourceOptions, total=False):
    nordic_point_inputs: NordicPointInputs
    neotoma_manifest_sha256: str
    historical_chronology: HistoricalChronologyRequest
    animal_point_inputs: AnimalPointInputs
    animal_chronology_inputs: AnimalChronologyInputs


class _MapSourceOptions(_SourceResourceOptions, total=False):
    nordic_point_inputs: NordicPointInputs
    nordic_polygon_inputs: NordicPolygonInputs
    animal_point_inputs: AnimalPointInputs
    animal_chronology_inputs: AnimalChronologyInputs
    neotoma_manifest_sha256: str
    raa_status_sha256: str
    fieldwork_inputs: FieldworkMediaInputs
    aadr_map_snapshot: AadrMapSnapshot
    historical_chronology: HistoricalChronologyRequest
    lake_inputs: SwedenLakeInputs


def generate_country_report(
    version_dir: Path,
    country: str,
    output_dir: Path,
    map_reference: tuple[str, str] | None = None,
    published_output_dir: Path | None = None,
    context_root: Path | None = None,
) -> CountryReport:
    """Read all AADR anno files for a version, filter by country, and write report artifacts."""
    version_dir = Path(version_dir)
    output_dir = Path(output_dir)
    published_output_dir = (
        Path(published_output_dir) if published_output_dir is not None else output_dir
    )
    normalized_country = country.strip()
    if not normalized_country:
        raise ValueError("Country is required to build a country report")

    manifest = build_homo_sapiens_runtime_manifest_for_version_dir(version_dir)
    samples, dataset_counts = load_species_samples(
        manifest,
        query=AdnaSampleQuery(political_entity=normalized_country),
    )
    localities = summarize_sample_localities(samples)
    version = version_dir.name
    report = CountryReport(
        country=normalized_country,
        version=version,
        generated_on=str(date.today()),
        total_unique_samples=len(samples),
        total_unique_localities=len(localities),
        dataset_row_counts=dict(sorted(dataset_counts.items())),
        samples=tuple(samples),
        localities=tuple(localities),
        output_dir=published_output_dir,
    )

    def publish_country_bundle(staging_output_dir: Path) -> None:
        publish_country_report_bundle(
            staging_output_dir,
            report=report,
            country=normalized_country,
            version=version,
            map_reference=map_reference,
            build_country_report_summary_fn=build_country_report_summary,
            render_sample_markdown_fn=render_sample_markdown,
            render_summary_markdown_fn=render_summary_markdown,
            write_localities_csv_fn=write_localities_csv,
            write_samples_csv_fn=write_samples_csv,
            write_samples_geojson_fn=write_samples_geojson,
            write_summary_json_fn=write_summary_json,
            context_root=context_root,
        )

    publish_into_staging_dir(output_dir, publish_country_bundle)
    return report


def generate_multi_country_map(
    version_dir: Path,
    countries: Iterable[str],
    output_dir: Path,
    title: str,
    slug: str,
    context_root: Path | None = None,
    published_output_dir: Path | None = None,
    geography_scope: GeographicScope | None = None,
    *,
    publication_capture_root: Path | None = None,
    source_resource_catalogue: AtlasResourceCatalogueInput | None = None,
    historical_chronology: HistoricalChronologyRequest | None = None,
    lake_inputs: SwedenLakeInputs | None = None,
    nordic_point_inputs: NordicPointInputs | None = None,
    nordic_polygon_inputs: NordicPolygonInputs | None = None,
    animal_point_inputs: AnimalPointInputs | None = None,
    animal_chronology_inputs: AnimalChronologyInputs | None = None,
    neotoma_manifest_sha256: str | None = None,
    raa_status_sha256: str | None = None,
    fieldwork_inputs: FieldworkMediaInputs | None = None,
    aadr_map_snapshot: AadrMapSnapshot | None = None,
) -> MultiCountryMapReport:
    """Write a shared interactive map for multiple countries with country toggles."""
    if nordic_point_inputs is not None and (
        context_root is None
        or Path(context_root).absolute() != nordic_point_inputs.context_root
    ):
        raise ValueError("Nordic point capture requires its bound context")
    if nordic_polygon_inputs is not None and (
        context_root is None
        or Path(context_root).absolute() != nordic_polygon_inputs.context_root
    ):
        raise ValueError("Nordic polygon capture requires its bound context")
    if animal_point_inputs is not None and (
        context_root is None
        or Path(context_root).absolute() != animal_point_inputs.context_root
    ):
        raise ValueError("animal point capture requires its bound context")
    if aadr_map_snapshot is not None and type(aadr_map_snapshot) is not AadrMapSnapshot:
        raise ValueError("AADR snapshot must be an exact captured snapshot")
    if (
        aadr_map_snapshot is not None
        and Path(version_dir).absolute()
        != Path(aadr_map_snapshot.manifest.source_bundles[0].tracked_root).absolute()
    ):
        raise ValueError("AADR snapshot requires its bound release directory")
    if animal_chronology_inputs is not None and (
        type(animal_chronology_inputs) is not AnimalChronologyInputs
        or context_root is None
        or Path(context_root).absolute() != animal_chronology_inputs.context_root
    ):
        raise ValueError("animal chronology capture requires its bound context")
    if (
        neotoma_manifest_sha256 is not None
        and type(nordic_point_inputs) is not NordicPointInputs
    ):
        raise ValueError("Neotoma binding requires the captured Nordic point capture")
    if (
        fieldwork_inputs is not None
        and type(fieldwork_inputs) is not FieldworkMediaInputs
    ):
        raise ValueError("fieldwork media capture differs")
    if raa_status_sha256 is not None and context_root is None:
        raise ValueError("RAÄ status pin requires context")
    if historical_chronology is not None and context_root is None:
        raise ValueError("SEAD historical chronology requires context")
    version_dir = Path(version_dir)
    output_dir = Path(output_dir)
    published_output_dir = (
        Path(published_output_dir) if published_output_dir is not None else output_dir
    )

    source_resource_options: _MapSourceOptions = (
        {"source_resource_catalogue": source_resource_catalogue}
        if source_resource_catalogue is not None
        else {}
    )
    if historical_chronology is not None:
        source_resource_options["historical_chronology"] = historical_chronology
    if nordic_point_inputs is not None:
        source_resource_options["nordic_point_inputs"] = nordic_point_inputs
    if nordic_polygon_inputs is not None:
        source_resource_options["nordic_polygon_inputs"] = nordic_polygon_inputs
    if animal_point_inputs is not None:
        source_resource_options["animal_point_inputs"] = animal_point_inputs
    if animal_chronology_inputs is not None:
        source_resource_options["animal_chronology_inputs"] = animal_chronology_inputs
    if neotoma_manifest_sha256 is not None:
        source_resource_options["neotoma_manifest_sha256"] = neotoma_manifest_sha256
    if raa_status_sha256 is not None:
        source_resource_options["raa_status_sha256"] = raa_status_sha256
    if fieldwork_inputs is not None:
        source_resource_options["fieldwork_inputs"] = fieldwork_inputs
    if lake_inputs is not None:
        source_resource_options["lake_inputs"] = lake_inputs
    if aadr_map_snapshot is not None:
        source_resource_options["aadr_map_snapshot"] = aadr_map_snapshot
    normalized_countries = normalize_requested_countries(countries)
    if not normalized_countries:
        raise ValueError(
            "At least one country is required to build a multi-country map"
        )
    effective_geography_scope = (
        geography_scope
        if geography_scope is not None
        else infer_publication_scope(normalized_countries)
    )
    manifest = (
        aadr_map_snapshot.manifest
        if aadr_map_snapshot is not None
        else build_homo_sapiens_runtime_manifest_for_version_dir(version_dir)
    )

    map_inputs = load_multi_country_map_inputs(
        version_dir=version_dir,
        countries=normalized_countries,
        load_country_samples_fn=lambda **kwargs: (
            aadr_map_snapshot.load_country(kwargs["country"])
            if aadr_map_snapshot is not None
            else load_species_samples(
                manifest, query=AdnaSampleQuery(political_entity=kwargs["country"])
            )
        ),
    )
    version = version_dir.name
    generated_on = str(date.today())
    map_report = MultiCountryMapReport(
        title=title,
        slug=slug,
        version=version,
        generated_on=generated_on,
        countries=normalized_countries,
        country_sample_counts=map_inputs.country_sample_counts,
        total_unique_samples=len(map_inputs.all_samples),
        output_dir=published_output_dir,
        scope_key=effective_geography_scope.key,
        scope_label=effective_geography_scope.label,
        scope_kind=effective_geography_scope.kind,
        parent_scope_key=effective_geography_scope.parent_key,
    )

    def publish_map_bundle(staging_output_dir: Path) -> None:
        publish_multi_country_map_bundle(
            staging_output_dir,
            report=map_report,
            title=title,
            version=version,
            generated_on=generated_on,
            countries=normalized_countries,
            country_sample_counts=map_inputs.country_sample_counts,
            all_samples=map_inputs.all_samples,
            context_root=context_root,
            geography_scope=effective_geography_scope,
            asset_base_path="./_map_assets",
            build_atlas_bundle_paths_fn=build_atlas_bundle_paths,
            build_context_layers_fn=build_context_layers,
            build_multi_country_map_summary_fn=build_multi_country_map_summary,
            build_samples_geojson_fn=build_samples_geojson,
            copy_map_assets_fn=copy_map_assets,
            write_static_map_document_fn=write_static_map_document,
            render_multi_country_map_markdown_fn=render_multi_country_map_markdown,
            write_summary_json_fn=write_summary_json,
            publication_capture_root=publication_capture_root,
            **source_resource_options,
        )

    if (
        historical_chronology is None
        and nordic_point_inputs is None
        and nordic_polygon_inputs is None
        and raa_status_sha256 is None
        and fieldwork_inputs is None
    ):
        publish_into_staging_dir(output_dir, publish_map_bundle)
    else:

        def validate_map(output: Path) -> None:
            if fieldwork_inputs is not None:
                fieldwork_inputs.validate_staged(output)
            if raa_status_sha256 is not None:
                validate_pinned_raa_publication(output, raa_status_sha256)
            if nordic_point_inputs is not None:
                nordic_point_inputs.validate_staged(output)
            if nordic_polygon_inputs is not None:
                nordic_polygon_inputs.validate_staged(output)
            if historical_chronology is not None:
                if context_root is None:
                    raise ValueError("SEAD historical chronology requires context")
                validate_staged_site_copy(
                    context_root, output, historical_chronology.lineage_sha256
                )

        publish_into_staging_dir(output_dir, publish_map_bundle, validate=validate_map)
    return map_report


def generate_published_reports(
    version_dir: Path,
    countries: Iterable[str],
    output_root: Path,
    title: str = DEFAULT_ATLAS_TITLE,
    slug: str = DEFAULT_ATLAS_SLUG,
    context_root: Path | None = None,
    published_output_root: Path | None = None,
    *,
    source_resource_catalogue: AtlasResourceCatalogueInput | None = None,
    animal_point_inputs: AnimalPointInputs | None = None,
    animal_chronology_inputs: AnimalChronologyInputs | None = None,
    nordic_point_inputs: NordicPointInputs | None = None,
    neotoma_manifest_sha256: str | None = None,
    historical_chronology: HistoricalChronologyRequest | None = None,
) -> PublishedReportsReport:
    """Generate reports with optional, caller-selected map source inputs."""
    from .bundles.nordic_source_selection import (
        validate_nordic_selection,
        verify_nordic_selection,
    )

    validate_nordic_selection(
        context_root,
        output_root,
        nordic_point_inputs,
        neotoma_manifest_sha256,
        historical_chronology,
    )
    verify_nordic_selection(context_root, nordic_point_inputs, historical_chronology)
    version_dir = Path(version_dir)
    output_root = Path(output_root)
    validate_animal_map_inputs(
        context_root, animal_point_inputs, animal_chronology_inputs
    )
    validate_animal_map_output(
        context_root, output_root, animal_point_inputs, animal_chronology_inputs
    )
    published_output_root = (
        Path(published_output_root)
        if published_output_root is not None
        else output_root
    )

    source_resource_options: _PublishedReportOptions = (
        {"source_resource_catalogue": source_resource_catalogue}
        if source_resource_catalogue is not None
        else {}
    )
    if animal_point_inputs is not None:
        source_resource_options["animal_point_inputs"] = animal_point_inputs
    if animal_chronology_inputs is not None:
        source_resource_options["animal_chronology_inputs"] = animal_chronology_inputs
    if nordic_point_inputs is not None:
        source_resource_options["nordic_point_inputs"] = nordic_point_inputs
    if neotoma_manifest_sha256 is not None:
        source_resource_options["neotoma_manifest_sha256"] = neotoma_manifest_sha256
    if historical_chronology is not None:
        source_resource_options["historical_chronology"] = historical_chronology
    normalized_countries = normalize_requested_countries(countries)
    if not normalized_countries:
        raise ValueError("At least one country is required to publish reports")

    governed_markers = (
        Path("pollen-reconstruction/manifest.json"),
        Path("method-certification/original-r-reference/README.md"),
        Path("source-relations/neotoma/README.md"),
    )
    retained_domains = [
        marker.as_posix()
        for marker in governed_markers
        if (output_root / marker).exists()
    ]
    atlas_slug = slugify(slug)

    def publish(staging_output_root: Path) -> PublishedReportsReport:
        result = publish_published_reports_tree(
            staging_output_root,
            version_dir=version_dir,
            output_root=output_root,
            published_output_root=published_output_root,
            normalized_countries=normalized_countries,
            title=title,
            atlas_slug=atlas_slug,
            context_root=context_root,
            build_atlas_bundle_paths_fn=build_atlas_bundle_paths,
            build_published_reports_summary_fn=build_published_reports_summary,
            generate_country_report_fn=generate_country_report,
            generate_multi_country_map_fn=generate_multi_country_map,
            **source_resource_options,
            slugify_fn=slugify,
            write_summary_json_fn=write_summary_json,
        )
        if retained_domains:
            retain_existing_report_files(output_root, staging_output_root)
            publish_repository_output_sustainability_review(
                staging_output_root,
                data_root=(
                    Path(context_root)
                    if context_root is not None
                    else output_root.parents[1] / "data"
                ),
                docs_root=published_output_root.parent,
            )
            publish_report_portal(staging_output_root)
        verify_animal_map_source(
            context_root, animal_point_inputs, animal_chronology_inputs
        )
        verify_nordic_selection(
            context_root, nordic_point_inputs, historical_chronology
        )
        return result

    return publish_into_staging_dir(output_root, publish)


def refresh_animal_adna_foundation(
    *,
    data_root: Path,
    aadr_root: Path,
    report_root: Path,
    countries: Iterable[str],
    version: str,
    context_root: Path | None = None,
    species_names: Iterable[str] = TRACKED_ADNA_SPECIES,
    source_downloader: Callable[[str], tuple[bytes, str]] | None = None,
) -> AnimalFoundationRefreshReport:
    """Refresh tracked animal source capture, normalized data roots, and published report outputs."""
    data_root = Path(data_root)
    aadr_root = Path(aadr_root)
    report_root = Path(report_root)
    normalized_species = tuple(species_names)
    refresh_kwargs = {}
    if source_downloader is not None:
        refresh_kwargs["downloader"] = source_downloader
    refresh_source_library(data_root, **refresh_kwargs)
    from ..adna.workflow.normalization.cache_control import (
        clear_normalization_source_caches,
    )

    clear_normalization_source_caches()
    materialize_tracked_species_adna(data_root, species_names=normalized_species)
    materialize_animal_publication_artifacts(data_root)
    generate_published_reports(
        version_dir=aadr_root / version,
        countries=countries,
        output_root=report_root,
        title=DEFAULT_ATLAS_TITLE,
        slug=DEFAULT_ATLAS_SLUG,
        context_root=context_root if context_root is not None else data_root,
    )
    # Publication counts must describe the newly written atlas and country outputs.
    _materialize_cross_species_adna_artifacts(data_root, report_root=report_root)
    atlas_rows = build_tracked_animal_atlas_evidence_rows(data_root)
    refreshed_species_latin_names = tuple(
        resolve_species_definition(name).latin_name for name in normalized_species
    )
    refreshed_projects = tuple(
        sorted(
            row.project_accession
            for row in build_project_registry(data_root)
            if row.species_latin_name in refreshed_species_latin_names
        )
    )
    return AnimalFoundationRefreshReport(
        schema_version="animal-foundation-refresh.v1",
        refreshed_species_latin_names=refreshed_species_latin_names,
        refreshed_project_accessions=refreshed_projects,
        source_library_project_count=len(build_project_registry(data_root)),
        atlas_evidence_row_count=len(atlas_rows),
        version=version,
        data_root=data_root,
        report_root=report_root,
    )
