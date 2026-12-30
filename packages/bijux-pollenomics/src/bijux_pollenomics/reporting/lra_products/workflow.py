"""Build a local exploratory report through the existing shared atlas renderer."""

from __future__ import annotations

import math
import os
import tempfile
from dataclasses import replace
from html import escape
from importlib.resources import files
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError as SchemaValidationError

from ...analysis.lra.api import read_lra_product
from ...analysis.lra.inputs.point_age_schema import POINT_REVEALS_SCHEMA
from ...analysis.lra.inputs.regional_axis import regional_axis_posture
from ...analysis.lra.inputs.regional_draw_love import REGIONAL_DRAW_LOVE_REQUEST_SCHEMA
from ...analysis.lra.inputs.schema import REQUEST_SCHEMA
from ...core.geospatial.geojson import JsonObject
from ...core.owned_tree import publish_new_output_tree
from ..map_document.native_lra import bind_native_view
from ..map_document.render import write_static_map_document
from ..map_document.static_assets import write_static_atlas_assets
from ..rendering.artifacts import copy_map_assets
from ..scope_policy import MAP_SCOPE_POLICIES
from .contracts import (
    LRAPresentation,
    LRAPresentationRefusal,
    TemporalProfile,
    bound_bytes,
    calendar_supports,
    canonical,
    digest,
    json_object,
    validate_temporal_profile,
)
from .downloads import capture_product, write_downloads
from .geometry import validate_geometry
from .projection import project_sites
from .tables import input_rows, model_rows, numerical_tables


def _estimate_radial_support(row: dict[str, Any]) -> str:
    support = row.get("spatial_support")
    if not isinstance(support, dict):
        return "Support unavailable"
    if row["role"] == "regional" and support.get("kind") == "regional_basin_context":
        return "Regional basin"
    if (
        row["role"] != "local"
        or support.get("kind") != "local_radial_support_not_geographic_tessellation"
    ):
        return "Support unavailable"
    ring = support.get("ring")
    index = support.get("ring_index")
    if not isinstance(ring, dict) or type(index) is not int or index < 0:
        return "Support unavailable"
    inner, outer = ring.get("inner_m"), ring.get("outer_m")
    if (
        not isinstance(inner, (int, float))
        or not isinstance(outer, (int, float))
        or isinstance(inner, bool)
        or isinstance(outer, bool)
        or not math.isfinite(inner)
        or not math.isfinite(outer)
        or not 0 <= inner < outer
    ):
        return "Support unavailable"
    return f"Ring index {index} · {str(inner).removesuffix('.0')}–{str(outer).removesuffix('.0')} m"


def _report(
    manifest: dict[str, Any],
    request: dict[str, Any],
    rows: list[dict[str, Any]],
    tables: list[dict[str, Any]],
    sites: list[dict[str, Any]],
    *,
    map_available: bool,
    regional_parameters_verified: bool,
    native_source_verified: bool,
) -> str:
    def text(value: object) -> str:
        return escape(str(value), quote=True)

    supplied_draws = request["schema_version"] == "lra-regional-draw-love-request.v1"
    estimate_scope = (
        "<p>This local LOVE result uses supplied regional-cover draws in fractions, "
        "not measured regional pollen. Local cover is in fractions. This report "
        "retains the complete original numerical tables below and in downloads; "
        "typed estimate rows and a geographic map are unavailable for this profile. "
        "The saved request retains the draw-source binding, seed and configuration. "
        "Values retain original CSV decimal text; N/A remains missing. q10/q90 are "
        "method quantiles, not total uncertainty or held-out predictive intervals.</p>"
        if supplied_draws
        else "<p>REVEALS cover: percent. LOVE cover: fraction. "
        "Values retain original CSV decimal text; N/A remains missing. q10/q90 are method "
        "quantiles, not total uncertainty or held-out predictive intervals.</p>"
    )
    compatibility = (
        manifest.get("scientific_identity", {})
        .get("engine_scientific_manifest", {})
        .get("compatibility_mode")
    )
    if request["operation"] in {"reveals", "lra", "series"}:
        axis = regional_axis_posture(request)
        estimate_scope += (
            f"<p>Regional taxon-axis posture: {text(axis['status'])}. "
            f"{text(axis['limitation'])} "
            "Conditional bounds do not establish taxon identity, scientific validity "
            "or a complete vegetation composition.</p>"
        )
        estimate_scope += (
            "<p>Recorded regional parameters match the engine's typed input digest. "
            "This does not authenticate source data or validate the estimator.</p>"
            if regional_parameters_verified
            else "<p>Recorded regional parameters have not been independently compared "
            "with the engine's typed input digest. Direct execution-field checks "
            "do not authenticate source data or validate the estimator.</p>"
        )
    if (
        request.get("schema_version") == "lra-point-reveals-request.v1"
        and request.get("data_kind") == "source_observations"
    ):
        estimate_scope += (
            "<p>The point-source owners, ages and counts were checked against the "
            "retained evidence bytes. This is not source-use authorization or "
            "scientific approval.</p>"
            if native_source_verified
            else "<p>The point-source owners, ages and counts have not been "
            "independently checked against retained evidence bytes.</p>"
        )
    if compatibility == "analytical-love-clip-and-renormalize":
        estimate_scope += (
            "<p>Declared LOVE cover assumption: negative cover is set to zero and "
            "each draw is normalized to a total of one before summaries. The raw equation "
            "summaries and outlier diagnostics remain in the downloaded product. "
            "This assumption does not establish true taxon absence or field accuracy.</p>"
        )
    estimates = "".join(
        f'<tr data-row-id="{text(row["row_id"])}">'
        + "".join(
            f"<td>{text(row[key] if row[key] is not None else 'N/A')}</td>"
            for key in (
                "role",
                "site_id",
                "taxon",
                "statistic",
                "native_value",
                "native_unit",
            )
        )
        + f"<td data-estimate-support>{text(_estimate_radial_support(row))}</td></tr>"
        for row in rows
    )
    statuses = "".join(
        f"<li>{text(site['role'])} / {text(site['site_id'])}: {text(site['map_status'])}"
        f" {text(', '.join(site['reason_codes']))}</li>"
        for site in sites
    )
    source_tables = "".join(
        f"<details><summary>{text(table['member'])} ({table['data_row_count']} rows)</summary>"
        f"<pre>{text(canonical({'header': table['header'], 'rows': table['rows']}).decode())}</pre></details>"
        for table in tables
    )
    links = [
        ("product.zip", "Exact original product archive"),
        ("product/manifest.json", "Original product manifest"),
        ("manifest.json", "Presentation identities and all file hashes"),
        ("model-estimates.json", "Native estimates and full row lineage (JSON)"),
        ("model-estimates.csv", "Native estimates (CSV)"),
        ("numerical-tables.json", "All numerical CSV cells and source locators"),
        ("input-pollen.json", "Input pollen counts and source identities"),
        ("display-geometry.json", "Display geometry declaration"),
        ("site-accounting.json", "Mapped and refused sites"),
    ]
    downloads = "".join(
        f'<li><a href="{path}">{label}</a></li>' for path, label in links
    )
    return (
        (
            '<!doctype html><html lang="en"><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            "<title>Exploratory LRA report</title><main><h1>Exploratory LRA report</h1>"
            f"<p>Data kind: {text(request['data_kind'])}. Scientific acceptance: not evaluated. "
            "This local report does not authorize publication.</p>"
            "<p>Model estimates and input pollen are separate evidence roles. Display anchors "
            "are not regional footprints or geographic ring estimates. No propagation arrows, "
            "accepted classifications or empirical accuracy metrics are produced.</p>"
        )
        + (
            '<p><a href="map.html">Open synthetic display-anchor map</a></p>'
            if map_available
            else "<p>Map unavailable; all numerical values remain below and in downloads.</p>"
        )
        + (
            (
                "<p>This overview retains all rows. The linked map offers native "
                "model, taxon, site and bin selections with selected downloads.</p>"
                if map_available
                else "<p>This overview and its downloads retain all rows.</p>"
            )
            + "<h2>Native estimates</h2>"
            + estimate_scope
            + "<p>Local support lists the zero-based ring index and radial bounds in metres.</p>"
            + '<table><thead><tr><th scope="col">Role</th><th scope="col">Site</th>'
            '<th scope="col">Taxon</th><th scope="col">Statistic</th>'
            '<th scope="col">Value</th><th scope="col">Native unit</th>'
            '<th scope="col">Radial or basin support</th></tr></thead><tbody>'
            + estimates
            + "</tbody></table>"
            "<h2>Map accounting</h2><ul>" + statuses + "</ul>"
            "<h2>Downloads</h2><ul>" + downloads + "</ul>"
            "<h2>Request, source lineage, exclusions and uncertainty omissions</h2><pre>"
            + text(canonical(request).decode())
            + "</pre>"
            "<h2>Product metadata</h2><pre>"
            + text(canonical(manifest).decode())
            + "</pre>"
            "<h2>Complete original numerical CSV content</h2>"
            + source_tables
            + "</main></html>"
        )
    )


def _map(
    stage: Path,
    layers: list[dict[str, Any]],
    native_view: dict[str, Any],
    *,
    temporal_profile: TemporalProfile | None = None,
) -> str | None:
    if not layers:
        return None
    profile_options: dict[str, Any] = {}
    if temporal_profile is not None:
        profile_options = {
            "temporal_profile": temporal_profile,
            "native_lra": native_view,
        }
    assets = write_static_atlas_assets(
        stage,
        slug="lra-exploratory",
        version="presentation-v1" if temporal_profile is None else "presentation-v2",
        point_layers=layers,
        polygon_layers=[],
        **profile_options,
    )
    policy = replace(
        MAP_SCOPE_POLICIES["custom"],
        default_basemap="none",
        eyebrow_label="Exploratory synthetic model anchors",
        summary="Declared synthetic display anchors; no actual site geometry, land-cover truth or propagation is established.",
    )
    asset_directory = copy_map_assets(stage)
    (asset_directory / "native-lra.js").write_bytes(
        files("bijux_pollenomics.reporting.map_document")
        .joinpath("assets/native-lra.js")
        .read_bytes()
    )
    render_layers: list[JsonObject] = [dict(layer) for layer in layers]
    write_static_map_document(
        output_path=stage / "map.html",
        title="Exploratory synthetic LRA anchors",
        version="presentation-v1" if temporal_profile is None else "presentation-v2",
        generated_on="Source identities in the accompanying report",
        countries=(),
        policy=policy,
        point_layers=render_layers,
        polygon_layers=[],
        asset_base_path="_map_assets",
        static_assets=assets,
        native_lra=native_view,
    )
    return str(assets.manifest["build_id"])


def render_lra_report(
    product_directory: Path,
    *,
    expected_manifest_sha256: str,
    geometry_path: Path,
    expected_geometry_sha256: str,
    destination: Path,
    temporal_profile: TemporalProfile | None = None,
    require_verified_regional_parameters: bool = False,
    native_source_input_root: Path | None = None,
) -> LRAPresentation:
    """Render verified saved bytes; optional typed checks load the identity implementation.

    Legacy mapping requires a synthetic paired nonnegative bin. Explicit signed
    opt-in requires calendar_bp with one sample/bin/component; unsupported source
    declarations refuse before staging. Geometry refusals retain valid chronology.
    Legacy unsupported cases retain original values/downloads. Existing outputs
    are never replaced; failed staging directories remain available for diagnosis.
    """
    validate_temporal_profile(temporal_profile)
    destination = destination.absolute()
    product_directory = product_directory.absolute()
    geometry_path = geometry_path.absolute()
    # Check visible spelling before lexical normalization: resolving a symlink
    # would conceal the unsupported alias even when followed by a dot segment.
    for path in (destination, product_directory, geometry_path):
        if any(parent.is_symlink() for parent in (path, *path.parents)):
            raise LRAPresentationRefusal("invalid_presentation_output", str(path))
    destination = Path(os.path.abspath(destination))
    product_directory = Path(os.path.abspath(product_directory))
    geometry_path = Path(os.path.abspath(geometry_path))
    if (
        destination == Path(destination.anchor)
        or any(parent.is_symlink() for parent in (destination, *destination.parents))
        or destination.is_relative_to(product_directory)
    ):
        raise LRAPresentationRefusal("invalid_presentation_output", str(destination))
    try:
        manifest, product = capture_product(
            product_directory,
            expected_manifest_sha256,
            require_verified_regional_parameters=require_verified_regional_parameters,
            native_source_input_root=native_source_input_root,
        )
        geometry_bytes = bound_bytes(geometry_path, expected_geometry_sha256)
        request = json_object(product["request.json"])
        schema = (
            REGIONAL_DRAW_LOVE_REQUEST_SCHEMA
            if request.get("schema_version") == "lra-regional-draw-love-request.v1"
            else POINT_REVEALS_SCHEMA
            if request.get("schema_version") == "lra-point-reveals-request.v1"
            else REQUEST_SCHEMA
        )
        Draft202012Validator(schema).validate(request)
        if temporal_profile is not None:
            calendar_supports(request)
        geometry = validate_geometry(
            json_object(geometry_bytes),
            manifest,
            request,
            product_manifest_sha256=expected_manifest_sha256,
        )
        tables = numerical_tables(product)
        rows = model_rows(
            tables,
            request,
            request_sha256=manifest["request_sha256"],
            temporal_profile=temporal_profile,
        )
        observations = input_rows(request)
        layers, sites = project_sites(
            request,
            manifest,
            rows,
            geometry,
            product_sha256=expected_manifest_sha256,
            geometry_sha256=expected_geometry_sha256,
            temporal_profile=temporal_profile,
        )
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists() or destination.is_symlink():
            raise FileExistsError(destination)
        stage = Path(
            tempfile.mkdtemp(
                prefix=f".{destination.name}.pending-", dir=destination.parent
            )
        )
        write_downloads(stage, product, rows, tables, observations)
        (stage / "display-geometry.json").write_bytes(geometry_bytes)
        (stage / "site-accounting.json").write_bytes(canonical(sites))
        (stage / "model-layers.json").write_bytes(canonical(layers))
        anchors = {
            row_id: (layer["key"], feature["record_id"])
            for layer in layers
            for feature in layer["features"]
            for row_id in feature["model_row_ids"]
        }
        native_view = {
            "schema_version": "lra-atlas-view.v1",
            "product_manifest_sha256": expected_manifest_sha256,
            "request_sha256": manifest["request_sha256"],
            "scientific_content_sha256": manifest["scientific_content_sha256"],
            "geometry_sha256": expected_geometry_sha256,
            "data_kind": request["data_kind"],
            "operation": request["operation"],
            "method": {
                "profile": request["method_profile"],
                "compatibility_mode": manifest.get("scientific_identity", {})
                .get("engine_scientific_manifest", {})
                .get("compatibility_mode"),
                "configuration": request["configuration"],
                "versions": request["versions"],
            },
            "scientific_acceptance": "not_evaluated",
            "native_source_identity": (
                "verified_retained_native_correspondence"
                if native_source_input_root is not None
                else "not_verified"
            ),
            "regional_parameter_identity": (
                "verified_typed_parameter_identity"
                if require_verified_regional_parameters
                else "not_verified_requires_separate_typed_input_check"
                if request["operation"] in {"reveals", "lra", "series"}
                else "not_applicable"
            ),
            "uncertainty_omissions": manifest["uncertainty_omissions"],
            "exclusions": request["exclusions"],
            "rows": rows,
            "sites": [
                dict(
                    site,
                    layer_key=next(
                        (
                            anchors[row_id][0]
                            for row_id in site["model_row_ids"]
                            if row_id in anchors
                        ),
                        None,
                    ),
                    anchor_id=next(
                        (
                            anchors[row_id][1]
                            for row_id in site["model_row_ids"]
                            if row_id in anchors
                        ),
                        None,
                    ),
                )
                for site in sites
            ],
        }
        if temporal_profile is not None:
            native_view.update(
                schema_version="lra-atlas-view.v2",
                temporal_profile=temporal_profile,
                temporal_axis="BP1950",
            )
        native_binding = bind_native_view(native_view)
        (stage / "native-view.json").write_text(
            native_binding["bytes"], encoding="ascii"
        )
        map_build_id = _map(
            stage, layers, native_view, temporal_profile=temporal_profile
        )
        (stage / "index.html").write_text(
            _report(
                manifest,
                request,
                rows,
                tables,
                sites,
                map_available=bool(layers),
                regional_parameters_verified=require_verified_regional_parameters,
                native_source_verified=native_source_input_root is not None,
            )
        )
        read_lra_product(
            stage / "product",
            expected_manifest_sha256=expected_manifest_sha256,
            require_verified_regional_parameters=require_verified_regional_parameters,
            native_source_input_root=native_source_input_root,
        )
        mapped = sum(site["map_status"] == "synthetic_anchor" for site in sites)
        payload = {
            "schema_version": "lra-presentation.v1",
            "status": "generated_exploratory",
            "scientific_acceptance": "not_evaluated",
            "native_source_identity": (
                "verified_retained_native_correspondence"
                if native_source_input_root is not None
                else "not_verified"
            ),
            "regional_parameter_identity": (
                "verified_typed_parameter_identity"
                if require_verified_regional_parameters
                else "not_verified_requires_separate_typed_input_check"
                if request["operation"] in {"reveals", "lra", "series"}
                else "not_applicable"
            ),
            "publication_authorized": False,
            "purpose": request["purpose"],
            "data_kind": request["data_kind"],
            "operation": request["operation"],
            "product_manifest_sha256": expected_manifest_sha256,
            "request_sha256": manifest["request_sha256"],
            "scientific_content_sha256": manifest["scientific_content_sha256"],
            "display_geometry_sha256": expected_geometry_sha256,
            "download_selection": "complete_product_and_all_rows_no_interactive_subset",
            "map_build_id": map_build_id,
            "native_view_sha256": native_binding["sha256"],
            "selected_download_serialization": "ECMAScript JSON.stringify + LF; UTF-8",
            "capabilities": {
                "native_selection_filters": bool(layers),
                "browser_acceptance": False,
                "regional_footprint": False,
                "geographic_ring_values": False,
                "validation_metrics": False,
                "propagation": False,
            },
            "table_projection_status": (
                "paired_native_rows"
                if request["operation"] == "lra"
                else "standalone_reveals_native_rows"
                if request["operation"] == "reveals"
                else "unsupported_operation_original_tables_retained"
            ),
            "counts": {
                "requested_sites": len(sites),
                "mapped_sites": mapped,
                "refused_sites": len(sites) - mapped,
                "model_rows": len(rows),
                "missing_model_values": sum(
                    row["native_value"] is None for row in rows
                ),
                "input_pollen_rows": len(observations),
                "numerical_csv_files": len(tables),
                "numerical_csv_data_rows": sum(
                    table["data_row_count"] for table in tables
                ),
                "numerical_csv_cells": sum(table["cell_count"] for table in tables),
                "excluded_request_records": len(request["exclusions"]),
            },
            "files": {
                path.relative_to(stage).as_posix(): digest(path.read_bytes())
                for path in sorted(stage.rglob("*"))
                if path.is_file()
            },
        }
        if temporal_profile is not None:
            payload.update(
                schema_version="lra-presentation.v2",
                temporal_profile=temporal_profile,
                temporal_axis="BP1950",
            )
        encoded = canonical(payload)
        (stage / "manifest.json").write_bytes(encoded)
        # Check input closure after all projections; a concurrent edit cannot be
        # silently incorporated into a report carrying the previous identity.
        capture_product(
            product_directory,
            expected_manifest_sha256,
            require_verified_regional_parameters=require_verified_regional_parameters,
            native_source_input_root=native_source_input_root,
        )
        bound_bytes(geometry_path, expected_geometry_sha256)
        for path in stage.rglob("*"):
            if path.is_file():
                with path.open("rb") as stream:
                    os.fsync(stream.fileno())
        publish_new_output_tree(
            final_output_root=destination, staging_output_root=stage
        )
        return LRAPresentation(
            destination,
            digest(encoded),
            expected_manifest_sha256,
            expected_geometry_sha256,
            mapped,
            len(sites) - mapped,
        )
    except LRAPresentationRefusal:
        raise
    except FileExistsError as exc:
        raise LRAPresentationRefusal(
            "presentation_output_exists", str(destination)
        ) from exc
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        IndexError,
        OverflowError,
        SchemaValidationError,
    ) as exc:
        raise LRAPresentationRefusal("invalid_lra_presentation", str(exc)) from exc
