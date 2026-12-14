"""Nonsemantic relative costs for balancing formal consumer tests.

Hints are rounded deciseconds from two hosted observations. Missing or stale
nodes are harmless; coverage is determined only by the collected test plan.
"""

from types import MappingProxyType

CONSUMER_COST_HINTS = MappingProxyType(
    {
        "packages/bijux-pollenomics-dev/tests/ci/formal/test_bokesjon_certificate.py::test_actual_bokesjon_certificate_with_audited_checker": 43,
        "packages/bijux-pollenomics-dev/tests/essd_reproduction/test_finite_panel_normalization.py::test_bokesjon_three_taxon_source_consumer": 46,
        "packages/bijux-pollenomics-dev/tests/landscape_history/landclim/test_directional_witness.py::test_all_retained_transitions_and_bands_reconcile": 40,
        "packages/bijux-pollenomics-dev/tests/landscape_history/landclim/test_directional_witness.py::test_retained_directional_cancellation_checker": 41,
        "packages/bijux-pollenomics-dev/tests/lra_validation/chronology/test_band_necessity.py::test_compiled_necessity_checker_binds_retained_sites_and_refuses_mutations": 68,
        "packages/bijux-pollenomics-dev/tests/lra_validation/test_deepest_pollen.py::test_checked_retained_and_adverse_completions": 102,
        "packages/bijux-pollenomics-dev/tests/lra_validation/test_deepest_pollen.py::test_native_source_inventory_matches_readiness": 41,
        "packages/bijux-pollenomics-dev/tests/lra_validation/test_deepest_pollen.py::test_source_depth_report_refuses_a_later_checker_rejection": 71,
        "packages/bijux-pollenomics-dev/tests/lra_validation/test_neotoma_first_observed.py::test_named_export_custody_preserves_refusals_without_event_promotion": 82,
        "packages/bijux-pollenomics-dev/tests/lra_validation/test_neotoma_first_observed.py::test_retained_betula_inventory_rejects_mutated_units_and_foreign_owner": 45,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_ancient_three_taxon.py::test_ancient_panel_refuses_changed_host_product": 42,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_ancient_three_taxon.py::test_ancient_panel_refuses_source_change_before_result": 44,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_ancient_three_taxon.py::test_bokesjon_ancient_three_taxon_panel_and_reader": 45,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_checked_age_membership.py::test_bokesjon_native_point_membership_shadow": 67,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_checked_marginal_membership.py::test_krag_native_marginal_membership_shadow": 113,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_checked_owner_resampling.py::test_source_owner_resampling_account": 71,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_grain_resampling.py::test_changed_source_during_grain_calculation_refuses_completion": 45,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_grain_resampling.py::test_retained_bokesjon_grain_law_is_opt_in": 44,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_point_membership_consumer.py::test_compiled_checker_runs_through_actual_product_consumer": 59,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_ppe_box_bound_checker.py::test_actual_boke_products_and_compiled_box_checker": 127,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_ppe_box_bound_checker.py::test_checker_cannot_mutate_an_earlier_corner_product": 100,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_ppe_box_sensitivity.py::test_changed_scenario_or_earlier_product_refuses[axis]": 42,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_ppe_box_sensitivity.py::test_changed_scenario_or_earlier_product_refuses[baseline]": 99,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_ppe_box_sensitivity.py::test_changed_scenario_or_earlier_product_refuses[corner]": 101,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_ppe_box_sensitivity.py::test_changed_scenario_or_earlier_product_refuses[fall_speed]": 48,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_ppe_box_sensitivity.py::test_changed_scenario_or_earlier_product_refuses[pooled]": 102,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_ppe_box_sensitivity.py::test_changed_scenario_or_earlier_product_refuses[ppe]": 62,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_ppe_box_sensitivity.py::test_changed_scenario_or_earlier_product_refuses[ppe_sd]": 52,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_ppe_box_sensitivity.py::test_source_bound_ppe_corner_products": 101,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_ppe_box_sensitivity.py::test_source_change_after_corners_refuses": 124,
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_three_taxon_checker.py::test_actual_source_and_compiled_checker": 50,
        "packages/bijux-pollenomics-dev/tests/source_completion/sead/test_single_split.py::test_checked_retained_single_splits": 80,
        "packages/bijux-pollenomics-lra/tests/regression/workflows/test_checked_finite_diagonal.py::test_actual_love_finite_diagonal_witness": 44,
        "packages/bijux-pollenomics-lra/tests/unit/reconstruction/test_large_conditioned_love_covariance.py::test_actual_love_reports_large_conditioned_covariance[legacy-radius-v1]": 44,
        "packages/bijux-pollenomics-lra/tests/unit/reconstruction/test_large_conditioned_love_covariance.py::test_actual_love_reports_large_conditioned_covariance[ordered-ring-id-v1]": 58,
        "packages/bijux-pollenomics/tests/unit/adna/workflow/adna_normalization/test_normalized_evidence.py::AdnaNormalizationUnitTests::test_normalized_animal_samples_are_final_non_pollen_evidence": 70,
        "packages/bijux-pollenomics/tests/unit/analysis/lra/outputs/test_normalization_evidence.py::test_bokesjon_reader_checks_source_bound_normalization_witness": 265,
        "packages/bijux-pollenomics/tests/unit/analysis/lra/outputs/test_three_taxon_reader.py::test_compiled_checker_reopens_real_product": 51,
        "packages/bijux-pollenomics/tests/unit/analysis/lra/outputs/test_three_taxon_reader.py::test_reader_checks_real_three_taxon_product": 66,
        "packages/bijux-pollenomics/tests/unit/collection/sources/sead/evidence/test_partial_period_reconciliation_retained.py::test_retained_source_reconciliation_preserves_eleven_sole_label_sites": 39,
    }
)
