"""Source-panel alternatives preserve whole-model windows and missingness."""

from copy import deepcopy
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.chronology_scenarios.review import (
    build_review,
)

from .test_decisions import fixture


def capture() -> dict[str, Any]:
    samples, ages, inventory = fixture()
    for row in samples:
        row["retained_screen_status"] = "necessary_candidate"
    claims = ages[samples[0]["sample_id"]]
    claims[0]["source_payload"]["age"] = 99
    claims[1]["source_payload"]["age"] = 100
    states = {
        samples[0]["sample_id"]: {
            "ages_present": True,
            "ages_null": False,
            "occurrences": 2,
        },
        samples[1]["sample_id"]: {
            "ages_present": True,
            "ages_null": False,
            "occurrences": 0,
        },
    }
    windows = []
    for model in (9, 10):
        for number in range(25):
            sample_ids = (
                [samples[0]["sample_id"]] if number == (0 if model == 9 else 1) else []
            )
            windows.append(
                {
                    "dataset_id": "neotoma:dataset:3",
                    "chronology_id": f"neotoma:chronology:2:{model}",
                    "window": number,
                    "sample_ids": sample_ids,
                    "reported_direct_nisp": 1 if sample_ids else None,
                }
            )
    obs = [
        {
            **samples[0],
            "source_unit": "NISP",
            "native_pollen_status": "literal_source_pollen",
            "reader_count_status": "count_candidate",
            "reader_typed_count": "5",
        }
    ]
    return {
        "counts": {"samples": samples, "observations": obs},
        "age_authority": {
            "ages": ages,
            "model_inventory": inventory,
            "refusals": {},
            "age_field_states": states,
        },
        "historical_endpoints": {"profile_windows": windows},
        "source_use_purpose": "private_test",
    }


def test_boundary_switch_preserves_whole_model_and_refuses_missing_endpoint() -> None:
    result = build_review(capture())
    assert result["summary"]["candidate_samples_with_two_source_point_models"] == 1
    assert result["summary"]["candidate_samples_changing_historical_slot"] == 1
    assert result["summary"]["candidate_samples_crossing_catalogue_domain"] == 1
    assert result["paired_bounds"]["maximum_paired_source_sites"] == 0
    assert (
        result["site_alternatives"][0]["status"] == "comparison_unavailable_under_both"
    )
    assert result["open_land_direction_status"].startswith("unavailable")
    assert (
        result["synthetic_mixing_control"]["status"]
        == "synthetic_control_not_real_core_evidence"
    )
    assert len(result["physical_mixing_refusals"]) == 1
    assert (
        result["physical_mixing_refusals"][0]["status"]
        == "not_assessed_no_qualified_physical_inputs_supplied"
    )


def test_source_owner_and_window_frame_are_required() -> None:
    source = capture()
    source["counts"]["observations"][0]["dataset_id"] = "foreign"
    with pytest.raises(ValueError, match="foreign"):
        build_review(source)
    source = capture()
    source["historical_endpoints"]["profile_windows"].pop()
    with pytest.raises(ValueError, match="complete window"):
        build_review(source)


def test_overflow_slot_can_switch_without_becoming_a_window() -> None:
    source = capture()
    source["age_authority"]["ages"]["neotoma:sample:1"][0]["source_payload"]["age"] = (
        11700
    )
    for row in source["historical_endpoints"]["profile_windows"]:
        if row["chronology_id"].endswith(":9") and row["window"] == 0:
            row["sample_ids"] = []
            row["reported_direct_nisp"] = None
    result = build_review(source)
    row = result["age_switches"][0]
    assert "at_or_above_11700_bp" in row["historical_point_slots"]
    assert row["different_slots"] is True


def test_same_age_type_default_conflict_is_visible_and_not_a_selection() -> None:
    source = capture()
    models = source["age_authority"]["model_inventory"]["neotoma:dataset:3"][
        "chronologies"
    ]["value"]
    models[1]["chronology"]["chronology"]["isdefault"] = True
    result = build_review(source)
    assert result["summary"]["conflicting_same_type_default_groups"] == 1
    assert result["conflicting_default_flags"][0]["chronology_ids"] == [
        "neotoma:chronology:2:10",
        "neotoma:chronology:2:9",
    ]
    assert result["summary"]["source_default_flag_scope"].startswith("unadjudicated")
    models[1]["chronology"]["chronology"]["modelagetype"] = "Varve years BP"
    assert build_review(source)["summary"]["conflicting_same_type_default_groups"] == 0


def test_three_source_models_are_all_compared_without_double_counting_samples() -> None:
    source = capture()
    model = deepcopy(
        source["age_authority"]["model_inventory"]["neotoma:dataset:3"]["chronologies"][
            "value"
        ][0]
    )
    model["chronology"]["chronologyid"] = 11
    source["age_authority"]["model_inventory"]["neotoma:dataset:3"]["chronologies"][
        "value"
    ].append(model)
    claim = deepcopy(source["age_authority"]["ages"]["neotoma:sample:1"][0])
    claim["chronology_claim_id"] = "c"
    claim["chronology_id"] = "neotoma:chronology:2:11"
    claim["source_payload"]["age"] = 150
    source["age_authority"]["ages"]["neotoma:sample:1"].append(claim)
    source["age_authority"]["age_field_states"]["neotoma:sample:1"]["occurrences"] = 3
    result = build_review(source)
    assert len(result["age_switches"]) == 3
    assert result["summary"]["candidate_samples_with_two_source_point_models"] == 0
    assert (
        result["summary"]["candidate_samples_with_alternative_source_point_models"] == 1
    )
    assert result["summary"]["candidate_samples_changing_historical_slot"] == 1


def test_refused_native_unit_remains_in_population_outer_bound() -> None:
    source = capture()
    source["age_authority"] = {
        "ages": {},
        "model_inventory": {},
        "age_field_states": {},
        "refusals": {"neotoma:dataset:3": "source_use_unavailable"},
    }
    source["historical_endpoints"]["profile_windows"] = []
    result = build_review(source)
    assert result["paired_bounds"] is None
    assert result["assigned_source_site_outer_bounds"]["lower_paired_source_sites"] == 0
    assert result["assigned_source_site_outer_bounds"]["upper_paired_source_sites"] == 1
    assert (
        result["excluded_native_units"][0]["reason"]
        == "unidentified_or_ambiguous_native_model"
    )


def test_catalogue_rule_counts_models_without_selecting_and_keeps_unknowns() -> None:
    source = capture()
    result = build_review(source)
    rule = result["catalogue_time_rule"]
    assert rule["assigned_samples_before"] == 2
    assert rule["assigned_sites_before"] == 1
    assert rule["sample_partition"] == {"mixed": 1, "no_comparable_point": 1}
    assert rule["samples_with_any_point_inside"] == 1
    assert rule["sites_with_any_point_inside"] == 1
    source["age_authority"] = {
        "ages": {},
        "model_inventory": {},
        "age_field_states": {},
        "refusals": {"neotoma:dataset:3": "source_use_unavailable"},
    }
    source["historical_endpoints"]["profile_windows"] = []
    refused = build_review(source)["catalogue_time_rule"]
    assert refused["sample_partition"] == {"source_use_refused": 2}
    assert refused["unknown_source_use_samples"] == 2
    assert refused["samples_with_any_point_inside"] == 0


def test_strong_source_panel_signal_does_not_restrict_modeled_cover_signs() -> None:
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.chronology_scenarios.comparisons import (
        Endpoint,
        IndicatorProfile,
        profile_direction,
    )
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.chronology_scenarios.review import (
        _joint_cover_direction_outer_bound,
    )

    strong = IndicatorProfile(
        "d",
        "site",
        "model",
        "historical_pollen",
        "reported_panel",
        Endpoint(("old",), 0, 100),
        Endpoint(("young",), 100, 100),
    )
    assert profile_direction(strong)["direction"] == "increase"
    bound = _joint_cover_direction_outer_bound()
    assert len(bound["allowed_direction_pairs"]) == 9
    assert bound["excluded_direction_pairs"] == []
    assert bound["probabilities"] is None
    assert (
        bound["information"] == "unidentified_full_sign_set_no_data_derived_restriction"
    )
    assert bound["attainability"] == "not_established_for_the_source_country_comparison"


def test_any_and_all_claim_endpoint_rules_are_distinct() -> None:
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.chronology_scenarios.review import (
        source_point_endpoint_consensus,
    )

    source = capture()
    result = source_point_endpoint_consensus(
        source["counts"]["samples"], source["age_authority"]
    )
    assert result["sites_with_any_claim_in_both_endpoints"] == 1
    assert result["sites_with_all_claims_in_both_endpoints"] == 0
    site = result["site_rows"][0]
    assert site["younger_any"][0]["sample_id"] == site["older_any"][0]["sample_id"]
    assert site["younger_all"] == site["older_all"] == []
    assert "not_a_coherent_model_pair" in result["scope"]
    reversed_source = deepcopy(source)
    reversed_source["counts"]["samples"].reverse()
    reversed_source["age_authority"]["ages"]["neotoma:sample:1"].reverse()
    assert result == source_point_endpoint_consensus(
        reversed_source["counts"]["samples"], reversed_source["age_authority"]
    )


def test_endpoint_consensus_preserves_refused_source_as_unknown() -> None:
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.chronology_scenarios.review import (
        source_point_endpoint_consensus,
    )

    source = capture()
    source["age_authority"]["refusals"] = {
        "neotoma:dataset:3": "source_use_unavailable"
    }
    source["age_authority"]["ages"] = {}
    result = source_point_endpoint_consensus(
        source["counts"]["samples"], source["age_authority"]
    )
    assert result["sites_with_source_use_refusals"] == 1
    assert result["site_rows"][0]["source_use_refused_samples"] == [
        "neotoma:sample:1",
        "neotoma:sample:2",
    ]
    assert result["site_rows"][0]["status"] == "source_use_incomplete"
