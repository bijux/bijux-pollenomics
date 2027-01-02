from __future__ import annotations

from collections.abc import Callable
import json
import os
from pathlib import Path
from typing import TypedDict

from ...adna.governance.atlas_candidates.point_inputs import (
    AnimalPointInputs,
    capture_animal_point_inputs,
)
from ...adna.governance.audit_catalogs import (
    build_public_animal_output_audit,
    render_public_animal_output_audit_markdown,
)
from ..adna.foundation_outputs import publish_animal_foundation_outputs
from ..adna.public_outputs import publish_public_animal_reporting_outputs
from ..adna.sample_chronology_context.captured_inputs import (
    AnimalChronologyInputs,
    capture_animal_chronology_inputs,
)
from ..context.nordic_point_inputs import NordicPointInputs
from ..geography import (
    GeographicScope,
    PublishedGeographyPlan,
    build_geography_onboarding_contract,
    render_geography_onboarding_contract_markdown,
    render_geography_scope_registry_markdown,
    render_geography_subset_validation_markdown,
)
from ..map_document.evidence_projection import HistoricalChronologyRequest
from ..map_document.source_resources import AtlasResourceCatalogueInput
from ..models import CountryReport, MultiCountryMapReport, PublishedReportsReport
from ..presentation import publish_report_portal
from ..review.repository_truth_outputs import publish_repository_truth_outputs
from ..review.sustainability_outputs import (
    publish_repository_output_sustainability_review,
)
from .nordic_source_selection import validate_nordic_selection, verify_nordic_selection
from .paths import (
    AtlasBundlePaths,
    build_country_bundle_paths,
    serialize_publication_path,
)
from .report_partitions.planning import build_report_partition_plan

__all__ = ["publish_published_reports_tree"]


class _AnimalMapOptions(TypedDict, total=False):
    nordic_point_inputs: NordicPointInputs
    neotoma_manifest_sha256: str
    historical_chronology: HistoricalChronologyRequest
    source_resource_catalogue: AtlasResourceCatalogueInput
    animal_point_inputs: AnimalPointInputs
    animal_chronology_inputs: AnimalChronologyInputs


def validate_animal_map_inputs(
    context_root: Path | None,
    animal_point_inputs: AnimalPointInputs | None,
    animal_chronology_inputs: AnimalChronologyInputs | None,
) -> None:
    """Keep held animal map inputs bound to their selected context root."""
    if animal_point_inputs is not None and (
        type(animal_point_inputs) is not AnimalPointInputs
        or context_root is None
        or Path(context_root).absolute() != animal_point_inputs.context_root
    ):
        raise ValueError("animal point capture requires its bound context")
    if animal_chronology_inputs is not None and (
        type(animal_chronology_inputs) is not AnimalChronologyInputs
        or context_root is None
        or Path(context_root).absolute() != animal_chronology_inputs.context_root
    ):
        raise ValueError("animal chronology capture requires its bound context")


def validate_animal_map_output(
    context_root: Path | None,
    output_root: Path,
    animal_point_inputs: AnimalPointInputs | None,
    animal_chronology_inputs: AnimalChronologyInputs | None,
) -> None:
    """Keep staged publication disjoint from the selected input tree."""
    if animal_point_inputs is None and animal_chronology_inputs is None:
        return
    if context_root is None:
        raise ValueError("animal map capture requires its bound context")
    context = Path(context_root).resolve()
    output = Path(output_root).resolve()
    if (
        output == context
        or output.is_relative_to(context)
        or context.is_relative_to(output)
    ):
        raise ValueError("animal map output overlaps the selected context")


def verify_animal_map_source(
    context_root: Path | None,
    animal_point_inputs: AnimalPointInputs | None,
    animal_chronology_inputs: AnimalChronologyInputs | None,
) -> None:
    """Refuse observable drift where sibling report outputs still read the root."""
    if animal_point_inputs is not None:
        assert context_root is not None
        capture_animal_point_inputs(context_root, animal_point_inputs.expected_sha256)
    if animal_chronology_inputs is not None:
        assert context_root is not None
        capture_animal_chronology_inputs(
            context_root, animal_chronology_inputs.expected_sha256
        )


def publish_published_reports_tree(
    staging_output_root: Path,
    *,
    version_dir: Path,
    output_root: Path,
    published_output_root: Path | None = None,
    normalized_countries: tuple[str, ...],
    title: str,
    atlas_slug: str,
    context_root: Path | None,
    build_atlas_bundle_paths_fn: Callable[..., AtlasBundlePaths],
    build_published_reports_summary_fn: Callable[..., dict[str, object]],
    generate_country_report_fn: Callable[..., object],
    generate_multi_country_map_fn: Callable[..., MultiCountryMapReport],
    slugify_fn: Callable[[str], str],
    write_summary_json_fn: Callable[[Path, dict[str, object]], None],
    source_resource_catalogue: AtlasResourceCatalogueInput | None = None,
    animal_point_inputs: AnimalPointInputs | None = None,
    animal_chronology_inputs: AnimalChronologyInputs | None = None,
    nordic_point_inputs: NordicPointInputs | None = None,
    neotoma_manifest_sha256: str | None = None,
    historical_chronology: HistoricalChronologyRequest | None = None,
) -> PublishedReportsReport:
    """Publish the full report tree as one world surface plus derived regional and country views."""
    for destination in (output_root, staging_output_root):
        validate_nordic_selection(
            context_root,
            destination,
            nordic_point_inputs,
            neotoma_manifest_sha256,
            historical_chronology,
        )
    verify_nordic_selection(
        context_root,
        nordic_point_inputs,
        historical_chronology,
        neotoma_manifest_sha256,
    )
    validate_animal_map_inputs(
        context_root, animal_point_inputs, animal_chronology_inputs
    )
    validate_animal_map_output(
        context_root, output_root, animal_point_inputs, animal_chronology_inputs
    )
    validate_animal_map_output(
        context_root,
        staging_output_root,
        animal_point_inputs,
        animal_chronology_inputs,
    )
    verify_animal_map_source(
        context_root, animal_point_inputs, animal_chronology_inputs
    )
    map_options: _AnimalMapOptions = {}
    if source_resource_catalogue is not None:
        map_options["source_resource_catalogue"] = source_resource_catalogue
    if animal_point_inputs is not None:
        map_options["animal_point_inputs"] = animal_point_inputs
    if animal_chronology_inputs is not None:
        map_options["animal_chronology_inputs"] = animal_chronology_inputs
    if nordic_point_inputs is not None:
        map_options["nordic_point_inputs"] = nordic_point_inputs
    if neotoma_manifest_sha256 is not None:
        map_options["neotoma_manifest_sha256"] = neotoma_manifest_sha256
    if historical_chronology is not None:
        map_options["historical_chronology"] = historical_chronology
    published_output_root = (
        Path(published_output_root)
        if published_output_root is not None
        else output_root
    )
    plan = build_report_partition_plan(
        normalized_countries,
        title=title,
        slug=atlas_slug,
        slugify_fn=slugify_fn,
    ).geography
    data_root = (
        context_root if context_root is not None else output_root.parents[1] / "data"
    )
    docs_root = published_output_root.parent
    enforce_release_gates = _looks_like_repository_publication_run(
        data_root=Path(data_root),
        docs_root=docs_root,
    )
    scope_reports: dict[str, MultiCountryMapReport] = {}
    world_scope = plan.world_scope
    shared_map_dir = staging_output_root.joinpath(*world_scope.output_dir_parts)
    map_report = generate_multi_country_map_fn(
        version_dir=version_dir,
        countries=world_scope.countries,
        output_dir=shared_map_dir,
        title=world_scope.map_title,
        slug=world_scope.slug,
        context_root=context_root,
        published_output_dir=published_output_root.joinpath(
            *world_scope.output_dir_parts
        ),
        geography_scope=world_scope,
        **map_options,
    )
    scope_reports[world_scope.key] = map_report

    regional_output_dirs: list[Path] = []
    for scope in plan.regional_scopes:
        scope_dir = staging_output_root.joinpath(*scope.output_dir_parts)
        scope_report = generate_multi_country_map_fn(
            version_dir=version_dir,
            countries=scope.countries,
            output_dir=scope_dir,
            title=scope.map_title,
            slug=scope.slug,
            context_root=context_root,
            published_output_dir=published_output_root.joinpath(
                *scope.output_dir_parts
            ),
            geography_scope=scope,
            **map_options,
        )
        scope_reports[scope.key] = scope_report
        regional_output_dirs.append(scope_dir)

    country_output_dirs: list[Path] = []
    country_reports: list[CountryReport] = []
    country_reports_by_scope_key: dict[str, CountryReport] = {}
    scope_lookup = {scope.key: scope for scope in plan.all_scopes()}
    for country_scope in plan.country_scopes:
        parent_scope = scope_lookup[str(country_scope.parent_key)]
        parent_report = scope_reports[str(country_scope.parent_key)]
        parent_dir = staging_output_root.joinpath(*parent_scope.output_dir_parts)
        parent_bundle_paths = build_atlas_bundle_paths_fn(
            output_dir=parent_dir,
            slug=parent_report.slug,
            version=parent_report.version,
        )
        country_dir = staging_output_root.joinpath(*country_scope.output_dir_parts)
        parent_map_path = str(
            Path(
                os.path.relpath(
                    parent_dir / parent_bundle_paths.map_html_path.name,
                    country_dir,
                )
            )
        )
        country_report = generate_country_report_fn(
            version_dir=version_dir,
            country=country_scope.countries[0],
            output_dir=country_dir,
            map_reference=(parent_report.title, parent_map_path),
            published_output_dir=published_output_root.joinpath(
                *country_scope.output_dir_parts
            ),
            context_root=context_root,
        )
        country_output_dirs.append(country_dir)
        if isinstance(country_report, CountryReport):
            country_reports.append(country_report)
            country_reports_by_scope_key[country_scope.key] = country_report

    summary_path = staging_output_root / "published_reports_summary.json"
    scientific_artifacts = publish_public_animal_reporting_outputs(
        staging_output_root,
        data_root=data_root,
        country_reports=tuple(country_reports),
        country_output_dirs=tuple(country_output_dirs),
        atlas_output_dir=shared_map_dir,
    )
    foundation_artifacts = publish_animal_foundation_outputs(
        staging_output_root,
        data_root=data_root,
        docs_root=docs_root,
    )
    animal_output_audit = build_public_animal_output_audit(
        data_root, staging_output_root
    )
    animal_output_audit["report_root"] = serialize_publication_path(
        published_output_root, publication_root=published_output_root
    )
    write_summary_json_fn(
        staging_output_root / "animal_output_audit.json",
        dict(animal_output_audit),
    )
    (staging_output_root / "animal_output_audit.md").write_text(
        render_public_animal_output_audit_markdown(animal_output_audit),
        encoding="utf-8",
    )
    _write_geography_packets(
        staging_output_root,
        plan=plan,
        scope_reports=scope_reports,
        country_reports=country_reports_by_scope_key,
        build_atlas_bundle_paths_fn=build_atlas_bundle_paths_fn,
        write_summary_json_fn=write_summary_json_fn,
    )
    repository_truth_artifacts = publish_repository_truth_outputs(
        staging_output_root,
        data_root=data_root,
        docs_root=docs_root,
    )
    scientific_artifacts = {**scientific_artifacts, **foundation_artifacts}
    release_gate_payload = json.loads(
        (staging_output_root / "animal_publication_release_gate.json").read_text(
            encoding="utf-8"
        )
    )
    if enforce_release_gates and not bool(release_gate_payload.get("overall_ok")):
        raise ValueError("Animal publication release gate failed")
    generated_report = PublishedReportsReport(
        version=map_report.version,
        generated_on=map_report.generated_on,
        countries=normalized_countries,
        shared_map_dir=published_output_root.joinpath(*world_scope.output_dir_parts),
        country_output_dirs=tuple(
            published_output_root.joinpath(*scope.output_dir_parts)
            for scope in plan.country_scopes
        ),
        summary_path=published_output_root / summary_path.name,
        regional_output_dirs=tuple(
            published_output_root.joinpath(*scope.output_dir_parts)
            for scope in plan.regional_scopes
        ),
        country_output_root=published_output_root.joinpath("countries"),
    )
    write_summary_json_fn(
        summary_path,
        build_published_reports_summary_fn(
            generated_report,
            map_report,
            plan=plan,
            scientific_artifacts=scientific_artifacts,
            repository_truth_artifacts=repository_truth_artifacts,
        ),
    )
    report_portal_artifacts = publish_report_portal(staging_output_root)
    publish_repository_output_sustainability_review(
        staging_output_root,
        data_root=Path(data_root),
        docs_root=docs_root,
    )
    repository_claim_audit = json.loads(
        (staging_output_root / "repository_claim_audit.json").read_text(
            encoding="utf-8"
        )
    )
    if enforce_release_gates and not bool(repository_claim_audit.get("overall_ok")):
        raise ValueError("Repository claim audit failed")
    scientific_artifacts.update(report_portal_artifacts)
    verify_animal_map_source(
        context_root, animal_point_inputs, animal_chronology_inputs
    )
    verify_nordic_selection(
        context_root,
        nordic_point_inputs,
        historical_chronology,
        neotoma_manifest_sha256,
    )
    return generated_report


def _looks_like_repository_publication_run(*, data_root: Path, docs_root: Path) -> bool:
    """Enable blocking release gates only when the full repository layout is present."""
    return all(
        path.exists()
        for path in (
            data_root / "README.md",
            docs_root / "index.md",
            docs_root.parent / "README.md",
        )
    )


def _write_geography_packets(
    output_root: Path,
    *,
    plan: PublishedGeographyPlan,
    scope_reports: dict[str, MultiCountryMapReport],
    country_reports: dict[str, CountryReport],
    build_atlas_bundle_paths_fn: Callable[..., AtlasBundlePaths],
    write_summary_json_fn: Callable[[Path, dict[str, object]], None],
) -> None:
    registry_payload: dict[str, object] = {
        "schema_version": "publication-geography-registry.v1",
        "scopes": [
            {
                "key": scope.key,
                "kind": scope.kind,
                "label": scope.label,
                "parent_key": scope.parent_key,
                "directory": str(Path(*scope.output_dir_parts)),
                "country_count": len(scope.countries),
                "countries": list(scope.countries),
            }
            for scope in plan.all_scopes()
        ],
    }
    write_summary_json_fn(
        output_root / "publication_geography_registry.json", registry_payload
    )
    (output_root / "publication_geography_registry.md").write_text(
        render_geography_scope_registry_markdown(registry_payload),
        encoding="utf-8",
    )

    subset_rows: list[dict[str, object]] = []
    for scope in (*plan.regional_scopes, *plan.country_scopes):
        parent_scope = next(
            parent for parent in plan.all_scopes() if parent.key == scope.parent_key
        )
        subset_rows.append(
            _build_subset_validation_row(
                output_root=output_root,
                scope=scope,
                parent_scope=parent_scope,
                parent_report=scope_reports[parent_scope.key],
                country_report=country_reports.get(scope.key),
                scope_report=scope_reports.get(scope.key),
                build_atlas_bundle_paths_fn=build_atlas_bundle_paths_fn,
            )
        )
    subset_payload: dict[str, object] = {
        "schema_version": "publication-geography-subset-validation.v1",
        "rows": subset_rows,
    }
    write_summary_json_fn(
        output_root / "publication_geography_subset_validation.json",
        subset_payload,
    )
    (output_root / "publication_geography_subset_validation.md").write_text(
        render_geography_subset_validation_markdown(subset_payload),
        encoding="utf-8",
    )
    _require_valid_geography_subsets(subset_rows)

    onboarding_payload = build_geography_onboarding_contract(
        published_countries=plan.world_scope.countries,
    )
    write_summary_json_fn(
        output_root / "publication_country_onboarding_contract.json",
        onboarding_payload,
    )
    (output_root / "publication_country_onboarding_contract.md").write_text(
        render_geography_onboarding_contract_markdown(onboarding_payload),
        encoding="utf-8",
    )


def _require_valid_geography_subsets(
    subset_rows: list[dict[str, object]],
) -> None:
    """Refuse publication when any governed parent-child subset has drifted."""
    invalid_subset_rows = [
        row
        for row in subset_rows
        if not all(
            row.get(field) is True
            for field in ("country_subset_ok", "animal_subset_ok", "human_subset_ok")
        )
    ]
    if invalid_subset_rows:
        invalid_scopes = ", ".join(str(row["scope"]) for row in invalid_subset_rows)
        raise ValueError(
            f"Publication geography subset validation failed for: {invalid_scopes}"
        )


def _build_subset_validation_row(
    *,
    output_root: Path,
    scope: GeographicScope,
    parent_scope: GeographicScope,
    parent_report: MultiCountryMapReport,
    country_report: CountryReport | None,
    scope_report: MultiCountryMapReport | None,
    build_atlas_bundle_paths_fn: Callable[..., AtlasBundlePaths],
) -> dict[str, object]:
    scope_dir = output_root.joinpath(*scope.output_dir_parts)
    if scope.kind == "country":
        if country_report is None:
            raise KeyError(f"Missing country report for scope {scope.key}")
        scope_human_ids = _load_country_human_sample_ids(
            scope_dir,
            country=scope.countries[0],
            version=country_report.version,
        )
        scope_animal_ids = _load_country_animal_evidence_ids(
            scope_dir,
            country=scope.countries[0],
            version=country_report.version,
        )
    else:
        if scope_report is None:
            raise KeyError(f"Missing map report for scope {scope.key}")
        scope_human_ids = _load_human_sample_ids(scope_dir, slug=scope_report.slug)
        scope_animal_ids = _load_animal_evidence_ids(
            scope_dir,
            slug=scope_report.slug,
            build_atlas_bundle_paths_fn=build_atlas_bundle_paths_fn,
        )
    parent_human_ids = _load_human_sample_ids(
        output_root.joinpath(*parent_scope.output_dir_parts),
        slug=parent_report.slug,
    )
    parent_animal_ids = _load_animal_evidence_ids(
        output_root.joinpath(*parent_scope.output_dir_parts),
        slug=parent_report.slug,
        build_atlas_bundle_paths_fn=build_atlas_bundle_paths_fn,
    )
    return {
        "scope": scope.label,
        "parent_scope": parent_scope.label,
        "country_subset_ok": set(scope.countries).issubset(parent_scope.countries),
        "animal_subset_ok": scope_animal_ids.issubset(parent_animal_ids),
        "human_subset_ok": scope_human_ids.issubset(parent_human_ids),
    }


def _load_human_sample_ids(scope_dir: Path, *, slug: str) -> set[str]:
    payload = json.loads(
        (scope_dir / f"{slug}_samples.geojson").read_text(encoding="utf-8")
    )
    features = payload.get("features", [])
    if not isinstance(features, list):
        return set()
    identifiers: set[str] = set()
    for feature in features:
        if not isinstance(feature, dict):
            continue
        properties = feature.get("properties", {})
        if not isinstance(properties, dict):
            continue
        genetic_id = str(properties.get("genetic_id", "")).strip()
        if genetic_id:
            identifiers.add(genetic_id)
    return identifiers


def _load_animal_evidence_ids(
    scope_dir: Path,
    *,
    slug: str,
    build_atlas_bundle_paths_fn: Callable[..., AtlasBundlePaths],
) -> set[str]:
    bundle_paths = build_atlas_bundle_paths_fn(
        output_dir=scope_dir, slug=slug, version="unused"
    )
    if not bundle_paths.animal_atlas_evidence_json_path.is_file():
        return set()
    payload = json.loads(
        bundle_paths.animal_atlas_evidence_json_path.read_text(encoding="utf-8")
    )
    if not isinstance(payload, dict):
        raise ValueError("Animal atlas evidence must be a JSON object")
    # V2 adds owned sample chronology; the evidence-row identity stays unchanged.
    if payload.get("schema_version") not in (
        "animal-atlas-evidence-rows.v1",
        "animal-atlas-evidence-rows.v2",
    ):
        raise ValueError("Animal atlas evidence schema version is unsupported")
    rows = payload.get("rows")
    if not isinstance(rows, list):
        raise ValueError("Animal atlas evidence rows must be a list")
    identifiers: set[str] = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Animal atlas evidence rows must be JSON objects")
        evidence_row_id = row.get("evidence_row_id")
        if (
            not isinstance(evidence_row_id, str)
            or not evidence_row_id
            or evidence_row_id != evidence_row_id.strip()
        ):
            raise ValueError(
                "Animal atlas evidence row identity must be exact nonblank text"
            )
        if evidence_row_id in identifiers:
            raise ValueError("Animal atlas evidence row identities must be unique")
        identifiers.add(evidence_row_id)
    return identifiers


def _load_country_human_sample_ids(
    scope_dir: Path,
    *,
    country: str,
    version: str,
) -> set[str]:
    bundle_paths = build_country_bundle_paths(scope_dir, country, version)
    payload = json.loads(bundle_paths.samples_geojson_path.read_text(encoding="utf-8"))
    features = payload.get("features", [])
    if not isinstance(features, list):
        return set()
    identifiers: set[str] = set()
    for feature in features:
        if not isinstance(feature, dict):
            continue
        properties = feature.get("properties", {})
        if not isinstance(properties, dict):
            continue
        genetic_id = str(properties.get("genetic_id", "")).strip()
        if genetic_id:
            identifiers.add(genetic_id)
    return identifiers


def _load_country_animal_evidence_ids(
    scope_dir: Path,
    *,
    country: str,
    version: str,
) -> set[str]:
    bundle_paths = build_country_bundle_paths(scope_dir, country, version)
    if not bundle_paths.animal_summary_json_path.is_file():
        return set()
    payload = json.loads(
        bundle_paths.animal_summary_json_path.read_text(encoding="utf-8")
    )
    sample_rows = payload.get("sample_rows", [])
    if not isinstance(sample_rows, list):
        return set()
    identifiers: set[str] = set()
    for row in sample_rows:
        if not isinstance(row, dict):
            continue
        evidence_row_id = str(row.get("evidence_row_id", "")).strip()
        if evidence_row_id:
            identifiers.add(evidence_row_id)
    return identifiers
