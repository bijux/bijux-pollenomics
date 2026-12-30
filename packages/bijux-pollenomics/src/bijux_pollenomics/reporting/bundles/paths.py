from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ...collection.contracts.country_bundle import country_aadr_artifact_names
from ..presentation.text import slugify

__all__ = [
    "AtlasBundlePaths",
    "CountryBundlePaths",
    "build_atlas_bundle_paths",
    "build_country_bundle_paths",
    "serialize_publication_path",
]


def serialize_publication_path(
    path: Path, *, publication_root: Path | None = None
) -> str:
    """Use a declared publication root or the containing bundle for local links.

    The standard repository mount keeps the established ``docs/report`` prefix.
    A custom mount uses paths relative to its own root, independent of the checkout.
    """
    candidate = Path(path)
    if publication_root is None:
        parts = candidate.parts
        for index in range(len(parts) - 2, -1, -1):
            if parts[index : index + 2] == ("docs", "report"):
                root = Path(*parts[: index + 2])
                break
        else:
            root = candidate
    else:
        root = Path(publication_root)
    try:
        relative = candidate.relative_to(root)
    except ValueError as error:
        raise ValueError("report member is outside its publication root") from error
    if ".." in relative.parts:
        raise ValueError("report member is outside its publication root")
    if root.parts[-2:] == ("docs", "report"):
        return (Path("docs/report") / relative).as_posix()
    return relative.as_posix()


@dataclass(frozen=True)
class CountryBundlePaths:
    output_dir: Path
    slug: str
    version: str
    readme_path: Path
    bundle_manifest_path: Path
    samples_csv_path: Path
    localities_csv_path: Path
    samples_geojson_path: Path
    samples_markdown_path: Path
    summary_json_path: Path
    animal_summary_json_path: Path
    animal_samples_csv_path: Path
    animal_samples_markdown_path: Path
    animal_species_csv_path: Path
    animal_localities_geojson_path: Path
    animal_citations_markdown_path: Path
    animal_warnings_markdown_path: Path
    lake_evidence_richness_json_path: Path
    lake_evidence_richness_registry_csv_path: Path
    lake_evidence_richness_scenarios_csv_path: Path
    lake_evidence_richness_bands_csv_path: Path
    lake_evidence_richness_geojson_path: Path
    lake_evidence_richness_map_html_path: Path
    lake_evidence_richness_markdown_path: Path
    lake_fieldwork_preparation_json_path: Path
    lake_fieldwork_preparation_csv_path: Path
    lake_fieldwork_preparation_markdown_path: Path
    lake_archaeology_sensitivity_json_path: Path
    lake_archaeology_sensitivity_csv_path: Path
    lake_archaeology_sensitivity_markdown_path: Path
    land_use_synthesis_json_path: Path
    land_use_synthesis_csv_path: Path
    land_use_synthesis_markdown_path: Path


@dataclass(frozen=True)
class AtlasBundlePaths:
    output_dir: Path
    slug: str
    version: str
    readme_path: Path
    bundle_manifest_path: Path
    map_html_path: Path
    map_static_assets_manifest_path: Path
    playback_storyboards_path: Path
    samples_geojson_path: Path
    animal_localities_geojson_path: Path
    domesticated_animal_localities_geojson_path: Path
    comparator_animal_localities_geojson_path: Path
    animal_atlas_evidence_csv_path: Path
    animal_atlas_evidence_json_path: Path
    animal_point_traceability_json_path: Path
    animal_sample_chronology_context_json_path: Path
    map_point_traceability_json_path: Path
    map_point_traceability_markdown_path: Path
    map_publication_contract_json_path: Path
    map_publication_contract_markdown_path: Path
    candidate_sites_csv_path: Path
    candidate_sites_json_path: Path
    candidate_sites_markdown_path: Path
    candidate_site_sensitivity_json_path: Path
    candidate_site_sensitivity_markdown_path: Path
    candidate_ranking_engine_manifest_path: Path
    evidence_surface_json_path: Path
    evidence_surface_markdown_path: Path
    scientific_review_json_path: Path
    scientific_review_markdown_path: Path
    summary_json_path: Path


def build_country_bundle_paths(
    output_dir: Path, country: str, version: str
) -> CountryBundlePaths:
    """Build the stable artifact paths for one country bundle."""
    output_dir = Path(output_dir)
    country_slug = slugify(country)
    filenames = country_aadr_artifact_names(country_slug, version)
    return CountryBundlePaths(
        output_dir=output_dir,
        slug=country_slug,
        version=version,
        readme_path=output_dir / filenames["readme"],
        bundle_manifest_path=output_dir / filenames["bundle_manifest"],
        samples_csv_path=output_dir / filenames["samples_csv"],
        localities_csv_path=output_dir / filenames["localities_csv"],
        samples_geojson_path=output_dir / filenames["samples_geojson"],
        samples_markdown_path=output_dir / filenames["samples_markdown"],
        summary_json_path=output_dir / filenames["summary_json"],
        animal_summary_json_path=output_dir
        / f"{country_slug}_animal_adna_{version}_summary.json",
        animal_samples_csv_path=output_dir
        / f"{country_slug}_animal_adna_{version}_samples.csv",
        animal_samples_markdown_path=output_dir
        / f"{country_slug}_animal_adna_{version}_samples.md",
        animal_species_csv_path=output_dir
        / f"{country_slug}_animal_adna_{version}_species.csv",
        animal_localities_geojson_path=output_dir
        / f"{country_slug}_animal_adna_{version}_localities.geojson",
        animal_citations_markdown_path=output_dir
        / f"{country_slug}_animal_adna_{version}_citations.md",
        animal_warnings_markdown_path=output_dir
        / f"{country_slug}_animal_adna_{version}_warnings.md",
        lake_evidence_richness_json_path=output_dir
        / f"{country_slug}_lake_evidence_richness_{version}.json",
        lake_evidence_richness_registry_csv_path=output_dir
        / f"{country_slug}_lake_evidence_richness_{version}_registry.csv",
        lake_evidence_richness_scenarios_csv_path=output_dir
        / f"{country_slug}_lake_evidence_richness_{version}_scenarios.csv",
        lake_evidence_richness_bands_csv_path=output_dir
        / f"{country_slug}_lake_evidence_richness_{version}_bands.csv",
        lake_evidence_richness_geojson_path=output_dir
        / f"{country_slug}_lake_evidence_richness_{version}.geojson",
        lake_evidence_richness_map_html_path=output_dir
        / f"{country_slug}_lake_evidence_richness_{version}_map.html",
        lake_evidence_richness_markdown_path=output_dir
        / f"{country_slug}_lake_evidence_richness_{version}.md",
        lake_fieldwork_preparation_json_path=output_dir
        / f"{country_slug}_lake_fieldwork_preparation_{version}.json",
        lake_fieldwork_preparation_csv_path=output_dir
        / f"{country_slug}_lake_fieldwork_preparation_{version}.csv",
        lake_fieldwork_preparation_markdown_path=output_dir
        / f"{country_slug}_lake_fieldwork_preparation_{version}.md",
        lake_archaeology_sensitivity_json_path=output_dir
        / f"{country_slug}_lake_archaeology_sensitivity_{version}.json",
        lake_archaeology_sensitivity_csv_path=output_dir
        / f"{country_slug}_lake_archaeology_sensitivity_{version}.csv",
        lake_archaeology_sensitivity_markdown_path=output_dir
        / f"{country_slug}_lake_archaeology_sensitivity_{version}.md",
        land_use_synthesis_json_path=output_dir
        / f"{country_slug}_land_use_synthesis_{version}.json",
        land_use_synthesis_csv_path=output_dir
        / f"{country_slug}_land_use_synthesis_{version}.csv",
        land_use_synthesis_markdown_path=output_dir
        / f"{country_slug}_land_use_synthesis_{version}.md",
    )


def build_atlas_bundle_paths(
    output_dir: Path, slug: str, version: str
) -> AtlasBundlePaths:
    """Build the stable artifact paths for one atlas bundle."""
    output_dir = Path(output_dir)
    atlas_slug = slugify(slug)
    return AtlasBundlePaths(
        output_dir=output_dir,
        slug=atlas_slug,
        version=version,
        readme_path=output_dir / "README.md",
        bundle_manifest_path=output_dir / f"{atlas_slug}_bundle.json",
        map_html_path=output_dir / f"{atlas_slug}_map.html",
        map_static_assets_manifest_path=output_dir / f"{atlas_slug}_map_assets.json",
        playback_storyboards_path=output_dir
        / f"{atlas_slug}_playback_storyboards.json",
        samples_geojson_path=output_dir / f"{atlas_slug}_samples.geojson",
        animal_localities_geojson_path=output_dir
        / f"{atlas_slug}_animal_localities.geojson",
        domesticated_animal_localities_geojson_path=output_dir
        / f"{atlas_slug}_domesticated_animal_localities.geojson",
        comparator_animal_localities_geojson_path=output_dir
        / f"{atlas_slug}_comparator_animal_localities.geojson",
        animal_atlas_evidence_csv_path=output_dir
        / f"{atlas_slug}_animal_atlas_evidence.csv",
        animal_atlas_evidence_json_path=output_dir
        / f"{atlas_slug}_animal_atlas_evidence.json",
        animal_point_traceability_json_path=output_dir
        / f"{atlas_slug}_animal_point_traceability.json",
        animal_sample_chronology_context_json_path=output_dir
        / f"{atlas_slug}_animal_sample_chronology_context.json",
        map_point_traceability_json_path=output_dir
        / f"{atlas_slug}_point_traceability.json",
        map_point_traceability_markdown_path=output_dir
        / f"{atlas_slug}_point_traceability.md",
        map_publication_contract_json_path=output_dir
        / f"{atlas_slug}_map_publication_contract.json",
        map_publication_contract_markdown_path=output_dir
        / f"{atlas_slug}_map_publication_contract.md",
        candidate_sites_csv_path=output_dir / f"{atlas_slug}_candidate_sites.csv",
        candidate_sites_json_path=output_dir / f"{atlas_slug}_candidate_sites.json",
        candidate_sites_markdown_path=output_dir / f"{atlas_slug}_candidate_sites.md",
        candidate_site_sensitivity_json_path=output_dir
        / f"{atlas_slug}_candidate_site_sensitivity.json",
        candidate_site_sensitivity_markdown_path=output_dir
        / f"{atlas_slug}_candidate_site_sensitivity.md",
        candidate_ranking_engine_manifest_path=output_dir
        / f"{atlas_slug}_candidate_ranking_engine_manifest.json",
        evidence_surface_json_path=output_dir / f"{atlas_slug}_evidence_surface.json",
        evidence_surface_markdown_path=output_dir / f"{atlas_slug}_evidence_surface.md",
        scientific_review_json_path=output_dir / f"{atlas_slug}_scientific_review.json",
        scientific_review_markdown_path=output_dir
        / f"{atlas_slug}_scientific_review.md",
        summary_json_path=output_dir / f"{atlas_slug}_summary.json",
    )
