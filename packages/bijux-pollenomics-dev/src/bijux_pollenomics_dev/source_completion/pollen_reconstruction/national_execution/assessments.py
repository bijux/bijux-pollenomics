"""Keep executed native observations separate from unqualified scientific requests."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict
from typing import Any

from bijux_pollenomics.analysis.lra.completeness.audit import (
    RunOutcome,
    reconcile_requests,
)

from ...swedish_source_use.neotoma_json import decode_neotoma_source
from .execution import ObservationBatch
from .planning import native_expected_requests, plan_requests
from .product_requests import (
    depth_requests,
    native_product_reference,
    receiver_preflight,
    scenario_requests,
)
from .receiver_geometry import GeometryAssessment
from .source_preparation import PreparedObservations


def assess_requests(
    prepared: PreparedObservations,
    scenarios: dict[str, Any],
    batch: ObservationBatch,
    *,
    geometry: Mapping[str, tuple[GeometryAssessment, ...]] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Reconcile actual supporting products and explicit non-admission records."""
    top = plan_requests(prepared.frame)
    depth = depth_requests(prepared.frame)
    models = scenario_requests(prepared.frame, scenarios)
    if geometry is None:
        geometry = receiver_preflight(prepared.frame)
    planned = (*top, *depth, *models)
    top_set = set(top)
    reference = (
        *native_expected_requests(prepared.native),
        *native_product_reference(prepared),
    )
    products = {product.site_id: product for product in batch.products}
    failed = {failure.site_id: failure for failure in batch.failures}
    allowed = set(decode_neotoma_source(prepared.authority_bytes).get("permitted", {}))
    outcomes = []
    for key in planned:
        if key.method == "native_depth_observations":
            site = int(key.entity_id.removeprefix("neotoma:site:"))
            dataset_ids = {
                f"neotoma:dataset:{dataset}"
                for parent, _unit, dataset in prepared.frame.datasets
                if parent == site
            }
            if not dataset_ids & allowed:
                outcomes.append(
                    RunOutcome(
                        key,
                        "rights_withheld",
                        "not_attempted",
                        "source_count_use_refused_before_analysis",
                        publication="withheld",
                    )
                )
            elif site in failed:
                outcomes.append(
                    RunOutcome(
                        key,
                        "eligible",
                        "technical_failure",
                        "native_depth_worker_technical_failure",
                    )
                )
            elif site in products:
                product = products[site]
                status = decode_neotoma_source(product.summary_bytes)["site"][
                    "depth_panel_status"
                ]
                outcomes.append(
                    RunOutcome(
                        key,
                        "eligible",
                        "valid",
                        "source_labelled_native_depth_product"
                        if status == "source_labelled_observations"
                        else "source_frame_with_explicit_unavailable_depth_panel",
                        publication="private",
                    )
                )
            else:
                outcomes.append(
                    RunOutcome(
                        key, "eligible", "pending", "native_depth_not_yet_attempted"
                    )
                )
        else:
            receiver_refusals = (
                tuple(sorted({item.status for item in geometry[key.entity_id]}))
                if key.method in {"regional_reveals", "local_love"}
                else ()
            )
            reason = (
                "approved_sample_chronology_and_pooling_not_supplied"
                if key.method in {"observations", "observed_window_profile"}
                else "qualified_regional_recipe_not_supplied"
                if key.method in {"regional_applicability", "regional_reveals"}
                else "qualified_local_recipe_and_radius_policy_not_supplied"
            )
            outcomes.append(
                RunOutcome(
                    key,
                    "ineligible",
                    "not_attempted",
                    reason,
                    (
                        "reviewed_ecological_taxon_panel_not_supplied",
                        "original_terrestrial_denominator_not_admitted",
                        "source_alternatives_do_not_select_a_scientific_chronology",
                        "model_source_use_not_assessed_by_observation_purpose",
                        *receiver_refusals,
                    ),
                )
            )
    rendered = [outcome.key for outcome in outcomes]
    audit = reconcile_requests(reference, planned, outcomes, rendered)
    rows = [
        {
            **asdict(outcome.key),
            "request_id": outcome.key.identity,
            "eligibility": outcome.eligibility,
            "execution": outcome.execution,
            "primary_reason": outcome.primary_reason,
            "secondary_reasons": list(outcome.secondary_reasons),
            "publication": outcome.publication,
            "rendered_scope": "private_data_for_permitted_native_depth;status_only_for_unadmitted_science",
        }
        for outcome in sorted(outcomes, key=lambda outcome: outcome.key)
    ]
    return rows, {
        "request_ids": sorted(key.identity for key in reference),
        "request_audit": audit,
        "top_level_stage_audit": reconcile_requests(
            native_expected_requests(prepared.native),
            top,
            [outcome for outcome in outcomes if outcome.key in top_set],
            top,
        ),
        "site_window_count": len(prepared.frame.sites) * 25,
        "top_level_stage_request_count": len(top),
        "native_depth_requests": len(depth),
        "conditional_component_requests": len(models),
        "component_requests_by_stage": {
            method: {
                panel: sum(
                    key.method == method and key.panel == panel for key in models
                )
                for panel in ("requested_open_vegetation", "requested_cereals")
            }
            for method in ("observed_window_profile", "regional_reveals", "local_love")
        },
        "residual_scope": "No residual is defined without an approved partition and denominator; values remain null and are not counted as residual fit requests.",
        "observed_site_products": len(products),
        "actual_regional_local_fits": 0,
        "scientific_admission": False,
        "source_edition_comparison": {
            "distinct_authorized_second_edition_available": False,
            "statement": "No second source edition was compared; this is one frozen register release.",
        },
        "incremental_candidate": {
            "reported_native_site_id": 42786,
            "reported_dataset_id": 75910,
            "reported_doi": "10.21233/hn6c-t168",
            "in_frozen_register": any(
                dataset == 75910 for _site, _unit, dataset in prepared.frame.datasets
            ),
            "decision": "No new source was added. The issue lead is not provider, capture, ownership, rights or scientific admission evidence.",
        },
        "training_design": {
            "admitted_training_sites": [],
            "empty_exclusions": [],
            "exclusion_scope": "No declared source site was filtered out; unavailable scientific requests have explicit outcomes.",
            "pairwise_distance_statistic": None,
            "pairwise_distance_scope": "No training panel was admitted and no multi-site distance statistic is advertised.",
            "non_point_policy": "No automatic centroid or representative point is inferred. A modelling request needs an explicitly authorized and justified centre/footprint policy.",
            "radius_policy": "No qualified model radius was supplied; this does not gate permitted native-depth observations.",
        },
        "scope": "complete_declared_engineering_accounting;not_complete_national_model_fits_or_human_scientific_acceptance",
    }
