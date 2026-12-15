"""Neotoma relational evidence projection."""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping
import hashlib
from pathlib import Path
from typing import cast

from bijux_pollenomics.analysis.propagation.source_chronology import (
    SOURCE_NODE_CONFIG_DIGEST,
    SourceNodeContext,
    derive_neotoma_source_chronology_nodes,
)
from bijux_pollenomics.evidence.sources.neotoma import (
    read_validated_neotoma_relational_manifest,
)
from bijux_pollenomics.evidence.sources.neotoma.taxon_identity import (
    invalid_source_taxon_identifier,
)
from bijux_pollenomics.reporting.source_chronology import (
    build_source_chronology_atlas_projection,
)
from bijux_pollenomics.reporting.source_chronology.charcoal import (
    build_native_charcoal_atlas_projection,
)

from .constants import (
    _UNAVAILABLE_CLASSIFICATION,
    _UNAVAILABLE_RELATION,
    PROJECTION_SCHEMA_VERSION,
)
from .io import (
    _decode_json_object,
    _mapping,
    _read_regular_bytes,
    _required_text,
    _safe_relative_path,
)
from .neotoma_browser_numbers import require_browser_safe_integers
from .neotoma_metadata.chronology import (
    chronology_model_tables,
    chronology_quality_tables,
    chronology_tab,
)
from .neotoma_metadata.observations import (
    OBSERVATION_FIELDS,
    observation_table,
    observation_variable_provenance,
)
from .neotoma_metadata.source_issues import source_issue_tables
from .neotoma_site_binding import (
    read_bound_neotoma_manifest,
    validate_neotoma_site_binding,
)
from .records import (
    _compact_rows_by_site,
    _features,
    _row_table,
    _set_feature_record_id,
    _unavailable,
    _unique_rows,
)

_GOVERNED_NEOTOMA_COUNTRY_CODES = frozenset({"DK", "FI", "NO", "SE"})


def _project_neotoma(
    context_root: Path,
    layer: MutableMapping[str, object],
    *,
    expected_manifest_sha256: str | None = None,
) -> tuple[
    list[dict[str, object]],
    dict[str, object],
    list[dict[str, object]],
]:
    relational_root = context_root / "neotoma" / "relational"
    manifest = (
        read_bound_neotoma_manifest(
            relational_root.absolute(), expected_manifest_sha256
        )
        if expected_manifest_sha256 is not None
        else read_validated_neotoma_relational_manifest(relational_root.absolute())
    )
    loaded_surfaces = {
        name: _load_neotoma_surface(relational_root, manifest, name)
        for name in (
            "sites",
            "collection_units",
            "datasets",
            "samples",
            "age_claims",
            "variables",
            "observations",
        )
    }
    manifest_surfaces = _mapping(manifest.get("surfaces"), "Neotoma surfaces")
    for name in ("chronologies", "chronology_controls", "conflicts", "orphans"):
        if name in manifest_surfaces:
            loaded_surfaces[name] = _load_neotoma_surface(
                relational_root, manifest, name
            )
    surfaces = {name: loaded[0] for name, loaded in loaded_surfaces.items()}
    sites = _unique_rows(
        surfaces["sites"],
        "site_id",
        "Neotoma sites",
    )
    governed_sites = _governed_neotoma_sites(sites)
    issue_tables, issue_accounting, issue_subjects, variant_coverage = (
        source_issue_tables(loaded_surfaces, set(sites), set(governed_sites))
    )
    model_tables = chronology_model_tables(
        loaded_surfaces,
        set(sites),
        source_issues_by_subject=issue_subjects,
        control_variant_ids_by_site=variant_coverage,
    )
    quality_tables = chronology_quality_tables(loaded_surfaces, set(sites))
    collection_rows = _compact_rows_by_site(
        surfaces["collection_units"],
        fields=("collection_unit_id", "source_collection_unit_id", "source_payload"),
        label="Neotoma collection unit",
    )
    dataset_rows = _compact_rows_by_site(
        surfaces["datasets"],
        fields=(
            "dataset_id",
            "collection_unit_id",
            "source_dataset_id",
            "source_payload",
        ),
        label="Neotoma dataset",
    )
    sample_rows = _compact_rows_by_site(
        surfaces["samples"],
        fields=(
            "sample_id",
            "collection_unit_id",
            "dataset_id",
            "source_sample_id",
            "source_analysis_unit_id",
            "source_analysis_unit_name",
            "source_sample_name",
            "source_igsn",
            "source_depth",
            "source_thickness",
            "source_sample_analysts",
            "source_payload",
        ),
        label="Neotoma sample",
    )
    age_fields: tuple[str, ...] = (
        "chronology_claim_id",
        "subject_type",
        "subject_id",
        "source_record_id",
        "chronology_id",
        "chronology_name",
        "collection_unit_id",
        "dataset_id",
        "source_age_type",
        "source_age_unit",
        "source_age_value",
        "source_age_younger",
        "source_age_older",
        "younger_bp",
        "older_bp",
        "calibration_status",
        "comparability_status",
        "admission_reason",
        "refusal_reason",
        "is_default_chronology",
        "provenance_record_id",
        "source_relation_path",
    )
    age_claims = surfaces["age_claims"]
    if any("chronology_reference_status" in row for row in age_claims):
        age_fields += ("chronology_reference_status",)
        age_claims = [
            row
            if "chronology_reference_status" in row
            else {**row, "chronology_reference_status": "not_recorded"}
            for row in age_claims
        ]
    age_rows = _compact_rows_by_site(
        age_claims,
        fields=age_fields,
        label="Neotoma age claim",
    )
    observation_fields: tuple[str, ...] = OBSERVATION_FIELDS
    observation_source = surfaces["observations"]
    if any(invalid_source_taxon_identifier(row) for row in observation_source):
        observation_fields += ("source_taxon_identifier_status",)
        observation_source = [
            row
            if "source_taxon_identifier_status" in row
            and row["source_taxon_identifier_status"] != "not_recorded"
            else {**row, "source_taxon_identifier_status": "invalid_source_identifier"}
            if invalid_source_taxon_identifier(row)
            else {**row, "source_taxon_identifier_status": "not_recorded"}
            for row in observation_source
        ]
    observation_rows = _compact_rows_by_site(
        observation_variable_provenance(observation_source),
        fields=observation_fields,
        label="Neotoma observation",
    )
    observation_part_numbers = {
        _required_text(row.get("observation_id"), "Neotoma observation ID"): part
        for row, part in zip(
            surfaces["observations"],
            loaded_surfaces["observations"][1],
            strict=True,
        )
    }
    for rows in observation_rows.values():
        for row in rows:
            row[observation_fields.index("source_part_number")] = (
                observation_part_numbers[
                    _required_text(row[0], "Neotoma observation ID")
                ]
            )
    variable_fields = (
        "variable_id",
        "source_taxon_id",
        "source_reported_name",
        "source_semantics",
        "source_units",
    )
    variables = _unique_rows(
        surfaces["variables"],
        "variable_id",
        "Neotoma variables",
    )
    site_ids = set(sites)
    for label, grouped_rows in (
        ("collection units", collection_rows),
        ("datasets", dataset_rows),
        ("samples", sample_rows),
        ("age claims", age_rows),
        ("observations", observation_rows),
    ):
        unknown_site_ids = sorted(set(grouped_rows) - site_ids)
        if unknown_site_ids:
            raise ValueError(
                f"Neotoma {label} reference unknown sites: {unknown_site_ids[:5]}"
            )
    referenced_variable_ids = {
        _required_text(row[2], "Neotoma observation variable ID")
        for rows in observation_rows.values()
        for row in rows
    }
    if referenced_variable_ids != set(variables):
        raise ValueError("Neotoma variable and observation identities do not reconcile")

    source_snapshot_id = _required_text(
        manifest.get("source_snapshot_id"), "Neotoma source snapshot ID"
    )
    build_id = _required_text(manifest.get("build_id"), "Neotoma build ID")
    materialization_sha256 = _required_text(
        manifest.get("materialization_sha256"), "Neotoma materialization SHA-256"
    )
    records: list[dict[str, object]] = []
    observed_sites: set[str] = set()
    features = _features(layer)
    if expected_manifest_sha256 is not None:
        bound_ids: set[str] = set()
        for feature in features:
            source_id = _required_text(
                feature.get("evidence_row_id"), "Neotoma feature evidence_row_id"
            )
            site_id = f"neotoma:site:{source_id}"
            site = governed_sites.get(site_id)
            if site is None:
                raise ValueError(
                    f"Neotoma map feature has no governed-country relational site: {site_id}"
                )
            if site_id in bound_ids:
                raise ValueError(
                    f"Neotoma map features duplicate site identity: {site_id}"
                )
            bound_ids.add(site_id)
            validate_neotoma_site_binding(feature, site)
        if bound_ids != set(governed_sites):
            raise ValueError("Neotoma bound site coverage differs")
    for feature in features:
        source_site_id = _required_text(
            feature.get("evidence_row_id"), "Neotoma feature evidence_row_id"
        )
        site_id = f"neotoma:site:{source_site_id}"
        site = governed_sites.get(site_id)
        if site is None:
            raise ValueError(
                "Neotoma map feature has no governed-country relational site: "
                f"{site_id}"
            )
        _set_feature_record_id(feature, site_id)
        if site_id in observed_sites:
            raise ValueError(f"Neotoma map features duplicate site identity: {site_id}")
        observed_sites.add(site_id)
        site_age_rows = age_rows[site_id]
        site_observation_rows = observation_rows[site_id]
        site_variable_ids = sorted(
            {
                _required_text(row[2], "Neotoma observation variable ID")
                for row in site_observation_rows
            }
        )
        missing_variables = [
            variable_id
            for variable_id in site_variable_ids
            if variable_id not in variables
        ]
        if missing_variables:
            raise ValueError(
                f"Neotoma observations reference unknown variables: {missing_variables[:5]}"
            )
        variable_prefix = (
            "neotoma:variable:"
            if all(
                variable_id.startswith("neotoma:variable:")
                for variable_id in site_variable_ids
            )
            else "neotoma:"
        )
        site_variable_rows = [
            [variables[variable_id].get(field) for field in variable_fields]
            for variable_id in site_variable_ids
        ]
        records.append(
            {
                "record_id": site_id,
                "tabs": {
                    "overview": {
                        "source_family": "neotoma",
                        "site_id": site_id,
                        "source_site_id": source_site_id,
                        "country_code": site.get("country_code"),
                        "country_decision_status": site.get("country_decision_status"),
                    },
                    "samples": {
                        "collection_units": _row_table(
                            (
                                "collection_unit_id",
                                "source_collection_unit_id",
                                "source_payload",
                            ),
                            collection_rows[site_id],
                        ),
                        "datasets": _row_table(
                            (
                                "dataset_id",
                                "collection_unit_id",
                                "source_dataset_id",
                                "source_payload",
                            ),
                            dataset_rows[site_id],
                        ),
                        "samples": _row_table(
                            (
                                "sample_id",
                                "collection_unit_id",
                                "dataset_id",
                                "source_sample_id",
                                "source_analysis_unit_id",
                                "source_analysis_unit_name",
                                "source_sample_name",
                                "source_igsn",
                                "source_depth",
                                "source_thickness",
                                "source_sample_analysts",
                                "source_payload",
                            ),
                            sample_rows[site_id],
                        ),
                    },
                    "chronology": chronology_tab(
                        age_fields,
                        site_age_rows,
                        {
                            **model_tables[site_id],
                            "source_issues": issue_tables[site_id],
                            "source_quality": {
                                **quality_tables[site_id],
                                "source_scope": {
                                    "source_family": "neotoma",
                                    "source_snapshot_id": source_snapshot_id,
                                    "build_id": build_id,
                                    "materialization_sha256": materialization_sha256,
                                    "site_id": site_id,
                                    "country_code": site.get("country_code"),
                                },
                            },
                        },
                    ),
                    "pollen_composition": (
                        {
                            **observation_table(
                                observation_fields,
                                site_observation_rows,
                                variable_prefix,
                            ),
                            "variables": _row_table(
                                variable_fields,
                                site_variable_rows,
                                identifier_prefixes={"variable_id": variable_prefix},
                            ),
                            "aggregation_posture": "source rows retained without cross-unit summing",
                            "classification_status": "not_accepted",
                        }
                        if site_observation_rows
                        else _unavailable("neotoma_site_observations_not_available")
                    ),
                    "relation": dict(_UNAVAILABLE_RELATION),
                    "classification": dict(_UNAVAILABLE_CLASSIFICATION),
                    "provenance": {
                        "projection_schema_version": PROJECTION_SCHEMA_VERSION,
                        **{
                            target: manifest[source]
                            for source, target in (
                                ("schema_version", "materialization_schema_version"),
                                (
                                    "relational_snapshot_schema_version",
                                    "relational_snapshot_schema_version",
                                ),
                            )
                            if source in manifest
                        },
                        "source_snapshot_id": source_snapshot_id,
                        "build_id": build_id,
                        "materialization_sha256": materialization_sha256,
                        "record_locator": f"surfaces/sites#site_id={site_id}",
                        "compact_lineage_path": "data/neotoma/review/compact_relational_lineage.json",
                        "observation_locator_contract": "surfaces/observations/part-{source_part_number:05d}.json#observation_id={observation_id}",
                    },
                },
            }
        )
    if observed_sites != set(governed_sites):
        raise ValueError(
            "Neotoma map and governed-country relational site identities do not "
            "reconcile"
        )
    detail_surface_names = (
        "collection_units",
        "datasets",
        "samples",
        "age_claims",
        "observations",
        *(name for name in ("chronologies", "chronology_controls") if name in surfaces),
    )
    detail_row_denominators = {
        name: len(surfaces[name]) for name in detail_surface_names
    }
    detail_row_counts = {
        name: sum(row.get("site_id") in observed_sites for row in surfaces[name])
        for name in detail_surface_names
    }
    projected_variable_ids = {
        _required_text(row[2], "Neotoma observation variable ID")
        for site_id in observed_sites
        for row in observation_rows[site_id]
    }
    # A shared variable is one native identity even when multiple sites use it.
    detail_row_denominators["variables"] = len(variables)
    detail_row_counts["variables"] = len(projected_variable_ids)
    excluded_detail_row_counts = {
        name: denominator - detail_row_counts[name]
        for name, denominator in detail_row_denominators.items()
    }
    source_node_result = derive_neotoma_source_chronology_nodes(
        observations=surfaces["observations"],
        samples=surfaces["samples"],
        sites=surfaces["sites"],
        variables=surfaces["variables"],
        chronologies=surfaces["age_claims"],
        context=SourceNodeContext(
            config_digest=SOURCE_NODE_CONFIG_DIGEST,
            source_snapshot_id=source_snapshot_id,
            build_id=build_id,
        ),
    )
    source_projection = build_source_chronology_atlas_projection(
        source_node_result,
        detail_record_ids=governed_sites.keys(),
    )
    charcoal_projection = build_native_charcoal_atlas_projection(
        loaded_surfaces,
        projected_site_ids=governed_sites.keys(),
        source_snapshot_id=source_snapshot_id,
        build_id=build_id,
    )
    country_site_counts = {
        country_code: sum(
            1
            for site in governed_sites.values()
            if site.get("country_code") == country_code
        )
        for country_code in sorted(_GOVERNED_NEOTOMA_COUNTRY_CODES)
    }
    excluded_site_ids = sorted(set(sites) - set(governed_sites))
    accounting = {
        "source_feature_count": len(features),
        "source_site_denominator": len(sites),
        "governed_country_site_denominator": len(governed_sites),
        "governed_country_code_counts": country_site_counts,
        "projected_site_count": len(records),
        "unprojected_source_site_count": len(sites) - len(records),
        "excluded_unassigned_site_count": len(excluded_site_ids),
        "excluded_unassigned_site_ids": excluded_site_ids,
        "source_snapshot_id": source_snapshot_id,
        "build_id": build_id,
        "materialization_sha256": materialization_sha256,
        "detail_row_counts": detail_row_counts,
        "detail_row_denominators": detail_row_denominators,
        "excluded_detail_row_counts": excluded_detail_row_counts,
        "detail_row_exclusion_reason_code": "site_without_governed_country_assignment",
        "variable_count_semantics": (
            "unique_variable_ids; excluded_counts_include_only_ids_absent_from_projected_sites"
        ),
        "source_chronology": source_projection.reconciliation,
        "native_charcoal": charcoal_projection.reconciliation,
        "source_issues": issue_accounting,
    }
    if expected_manifest_sha256 is not None:
        accounting["site_binding"] = {
            "manifest_sha256": expected_manifest_sha256,
            "posture": "source_geometry_name_and_governed_country_only",
        }
    point_layers = [
        dict(layer)
        for layer in (
            *source_projection.point_layers,
            *charcoal_projection.point_layers,
        )
    ]
    require_browser_safe_integers((records, accounting, point_layers))
    return records, accounting, point_layers


def _governed_neotoma_sites(
    sites: Mapping[str, Mapping[str, object]],
) -> dict[str, Mapping[str, object]]:
    """Return only sites accepted into one of the four governed countries."""
    return {
        site_id: site
        for site_id, site in sites.items()
        if site.get("country_decision_status") == "assigned"
        and site.get("country_code") in _GOVERNED_NEOTOMA_COUNTRY_CODES
    }


def _load_neotoma_surface(
    root: Path, manifest: Mapping[str, object], surface_name: str
) -> tuple[list[Mapping[str, object]], tuple[int, ...]]:
    surfaces = _mapping(manifest.get("surfaces"), "Neotoma surfaces")
    surface = _mapping(surfaces.get(surface_name), f"Neotoma {surface_name} surface")
    parts = surface.get("parts")
    if not isinstance(parts, list) or any(
        not isinstance(row, Mapping) for row in parts
    ):
        raise ValueError(f"Neotoma {surface_name} parts are invalid")
    rows: list[Mapping[str, object]] = []
    part_numbers: list[int] = []
    for part_number, part_row in enumerate(
        cast(list[Mapping[str, object]], parts), start=1
    ):
        relative_path = _safe_relative_path(part_row.get("path"))
        expected_digest = _required_text(
            part_row.get("sha256"), f"Neotoma {relative_path} SHA-256"
        )
        payload_bytes = _read_regular_bytes(root / relative_path, relative_path)
        if hashlib.sha256(payload_bytes).hexdigest() != expected_digest:
            raise ValueError(f"Neotoma surface digest changed: {relative_path}")
        payload = _decode_json_object(payload_bytes, relative_path)
        raw_rows = payload.get("rows")
        if not isinstance(raw_rows, list) or any(
            not isinstance(row, Mapping) for row in raw_rows
        ):
            raise ValueError(f"Neotoma surface rows are invalid: {relative_path}")
        if payload.get("row_count") != len(raw_rows):
            raise ValueError(f"Neotoma surface row count changed: {relative_path}")
        rows.extend(cast(list[Mapping[str, object]], raw_rows))
        part_numbers.extend([part_number] * len(raw_rows))
    if surface.get("row_count") != len(rows):
        raise ValueError(f"Neotoma {surface_name} row count does not reconcile")
    return rows, tuple(part_numbers)
