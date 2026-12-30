"""Nonsemantic relative costs for balancing formal consumer tests.

Hints are rounded mean deciseconds for cases reaching three seconds in three
hosted runs. Missing or stale nodes are harmless; coverage is determined only
by the collected test plan. Sources: workflow runs 49523390241, 49524847982
and 49526902111; cross-run estimates do not guarantee future runner times.
"""

from types import MappingProxyType

RETAINED_CONSUMER_COST_HINTS = MappingProxyType(
    {
        "packages/bijux-pollenomics-dev/tests/ci/formal/test_bokesjon_certificate.py::test_actual_bokesjon_certificate_with_audited_checker": 49,
        "packages/bijux-pollenomics-dev/tests/essd_reproduction/test_finite_panel_normalization.py::test_bokesjon_three_taxon_source_consumer": 47,
        "packages/bijux-pollenomics-dev/tests/essd_reproduction/test_finite_panel_normalization.py::test_retained_abborrtjarnen_two_taxon_inverse_forward": 41,
        "packages/bijux-pollenomics-dev/tests/landscape_history/landclim/test_directional_witness.py::test_all_retained_transitions_and_bands_reconcile": 45,
        "packages/bijux-pollenomics-dev/tests/landscape_history/landclim/test_directional_witness.py::test_retained_directional_cancellation_checker": 51,
        "packages/bijux-pollenomics-dev/tests/lra_validation/chronology/test_band_necessity.py::test_compiled_necessity_checker_binds_retained_sites_and_refuses_mutations": 66,
        "packages/bijux-pollenomics-dev/tests/lra_validation/test_chronology_trace.py::test_retained_six_node_recurrences": 27,
        "packages/bijux-pollenomics-dev/tests/lra_validation/test_deepest_pollen.py::test_checked_retained_and_adverse_completions": 104,
        "packages/bijux-pollenomics-dev/tests/lra_validation/test_deepest_pollen.py::test_native_source_inventory_matches_readiness": 47,
        "packages/bijux-pollenomics-dev/tests/lra_validation/test_deepest_pollen.py::test_source_depth_report_refuses_a_later_checker_rejection": 63,
        "packages/bijux-pollenomics-dev/tests/lra_validation/test_deepest_resolution_plan.py::test_source_plans_with_compiled_checker": 214,
        "packages/bijux-pollenomics-dev/tests/lra_validation/test_neotoma_first_observed.py::test_named_export_custody_preserves_refusals_without_event_promotion": 63,
        "packages/bijux-pollenomics-dev/tests/lra_validation/test_neotoma_first_observed.py::test_retained_betula_inventory_rejects_mutated_units_and_foreign_owner": 47,
        "packages/bijux-pollenomics-dev/tests/lra_validation/test_neotoma_version_rosters.py::test_retained_version_rosters_are_checked": 55,
        "packages/bijux-pollenomics-dev/tests/source_completion/land_use/test_hyde_trajectory_sensitivity.py::test_retained_country_trajectories_and_all_paths": 32,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_ancient_three_taxon.py::test_ancient_panel_refuses_changed_host_product": 40,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_ancient_three_taxon.py::test_ancient_panel_refuses_source_change_before_result": 45,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_ancient_three_taxon.py::test_ancient_panel_refuses_wrong_fraxinus_count": 33,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_ancient_three_taxon.py::test_bokesjon_ancient_three_taxon_panel_and_reader": 50,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_checked_age_membership.py::test_bokesjon_native_point_membership_shadow": 80,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_checked_marginal_membership.py::test_krag_native_marginal_membership": 129,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_checked_owner_resampling.py::test_source_owner_resampling_account": 86,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_grain_resampling.py::test_changed_source_during_grain_calculation_refuses_completion": 45,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_grain_resampling.py::test_retained_bokesjon_grain_law_is_opt_in": 47,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_owner_resampling_variance.py::test_bokesjon_variance_is_serialized_from_public_source": 29,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_point_membership_consumer.py::test_compiled_checker_runs_through_actual_product_consumer": 51,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_ppe_box_bound_checker.py::test_actual_boke_products_and_compiled_box_checker": 126,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_ppe_box_bound_checker.py::test_checker_cannot_mutate_an_earlier_corner_product": 109,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_ppe_box_sensitivity.py::test_changed_scenario_or_earlier_product_refuses[axis]": 51,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_ppe_box_sensitivity.py::test_changed_scenario_or_earlier_product_refuses[baseline]": 104,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_ppe_box_sensitivity.py::test_changed_scenario_or_earlier_product_refuses[corner]": 107,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_ppe_box_sensitivity.py::test_changed_scenario_or_earlier_product_refuses[fall_speed]": 52,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_ppe_box_sensitivity.py::test_changed_scenario_or_earlier_product_refuses[pooled]": 109,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_ppe_box_sensitivity.py::test_changed_scenario_or_earlier_product_refuses[ppe]": 59,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_ppe_box_sensitivity.py::test_changed_scenario_or_earlier_product_refuses[ppe_sd]": 53,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_ppe_box_sensitivity.py::test_source_bound_ppe_corner_products": 112,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_ppe_box_sensitivity.py::test_source_change_after_corners_refuses": 121,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_sampled_age_depth.py::test_compiled_sampled_order_consumer": 32,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_three_taxon_checker.py::test_actual_source_and_compiled_checker": 56,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_captured_cover.py::test_checked_captured_cover_and_refusals": 28,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_captured_cover.py::test_fixed_site_cover_consistency_uses_declared_inputs": 33,
        "packages/bijux-pollenomics-dev/tests/source_completion/sead/test_checked_key_ranges.py::test_retained_acquisition_roster": 30,
        "packages/bijux-pollenomics-dev/tests/source_completion/sead/test_coverage_bounds.py::test_checked_retained_coverage_bounds": 38,
        "packages/bijux-pollenomics-dev/tests/source_completion/sead/test_single_split.py::test_checked_retained_single_splits": 73,
        "packages/bijux-pollenomics-dev/tests/source_completion/test_nordic_joint_cover.py::test_retained_nordic_joint_maxima": 42,
        "packages/bijux-pollenomics-lra/tests/regression/workflows/test_checked_finite_diagonal.py::test_actual_love_finite_diagonal_witness": 56,
        "packages/bijux-pollenomics-lra/tests/unit/reconstruction/test_large_conditioned_love_covariance.py::test_actual_love_reports_large_conditioned_covariance[legacy-radius-v1]": 56,
        "packages/bijux-pollenomics-lra/tests/unit/reconstruction/test_large_conditioned_love_covariance.py::test_actual_love_reports_large_conditioned_covariance[ordered-ring-id-v1]": 49,
        "packages/bijux-pollenomics/tests/unit/adna/workflow/adna_normalization/test_normalized_evidence.py::AdnaNormalizationUnitTests::test_normalized_animal_samples_are_final_non_pollen_evidence": 71,
        "packages/bijux-pollenomics/tests/unit/analysis/lra/outputs/test_normalization_evidence.py::test_bokesjon_reader_checks_source_bound_normalization_witness": 321,
        "packages/bijux-pollenomics/tests/unit/analysis/lra/outputs/test_three_taxon_reader.py::test_compiled_checker_reopens_real_product": 44,
        "packages/bijux-pollenomics/tests/unit/analysis/lra/outputs/test_three_taxon_reader.py::test_reader_checks_real_three_taxon_product": 64,
        "packages/bijux-pollenomics/tests/unit/collection/sources/sead/catalog/site_inventory/test_partial_relative_period_retained.py::test_retained_partial_periods_keep_site_and_claim_ownership": 40,
        "packages/bijux-pollenomics/tests/unit/collection/sources/sead/evidence/test_partial_period_reconciliation_retained.py::test_retained_source_reconciliation_preserves_eleven_sole_label_sites": 39,
    }
)
