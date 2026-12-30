from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
import json
import math
from typing import Any
from zoneinfo import ZoneInfo

import pytest

from bijux_pollenomics.analysis.lra_validation.channels import (
    ObservationChannels,
    ObservedPollenAdmission,
    PollenChannel,
)
from bijux_pollenomics.analysis.lra_validation.contracts import (
    ValidationRefusal,
    canonical_json,
    manifest_sha256,
)
from bijux_pollenomics.analysis.lra_validation.evaluation import scoring
from bijux_pollenomics.analysis.lra_validation.evaluation.api import (
    EvaluationRow,
    EvaluationScope,
    ExternalInput,
    evaluate_final,
    validate_evaluation_policy,
)
from bijux_pollenomics.analysis.lra_validation.evaluation.contracts import (
    prediction_payload,
)
from bijux_pollenomics.analysis.lra_validation.experiments.configuration import (
    FITTED_METHOD,
    TRAINING_MEAN_METHOD,
)

from .support import (
    ACCESS,
    bind_prediction,
    policy_fixture,
    policy_payload,
    rows_fixture,
    scope_fixture,
    typed_policy_fixture,
    typed_rows_fixture,
)


def _with_fit_inputs(row: EvaluationRow, inputs: tuple[str, ...]) -> EvaluationRow:
    row = replace(row, fit_input_ids=inputs)
    envelope = prediction_payload(row)
    return replace(
        row,
        prediction_manifest_json=canonical_json(envelope),
        prediction_sha256=manifest_sha256(envelope),
    )


def _with_channels(scope: EvaluationScope) -> EvaluationScope:
    return replace(
        scope,
        observation_channels=tuple(
            ObservationChannels(
                site.record_id,
                site.group_id,
                (PollenChannel(site.pollen_observation_id, "a" * 64),),
                (site.vegetation_observation_id,),
            )
            for site in scope.sites
        ),
        dependency_graph=(
            *scope.dependency_graph,
            *(
                (key, ())
                for site in scope.sites
                for key in (site.pollen_observation_id, site.vegetation_observation_id)
            ),
        ),
    )


def test_unused_training_support_cannot_change_frozen_scores_or_denominators() -> None:
    scope = scope_fixture()
    rows = tuple(_with_fit_inputs(row, ("p0",)) for row in typed_rows_fixture(scope))
    expected = json.loads(
        evaluate_final(
            typed_policy_fixture(scope), scope=scope, rows=rows
        ).canonical_result_json
    )
    for support in (scope.sites[2].support, None):
        changed = replace(
            scope,
            sites=(
                scope.sites[0],
                replace(scope.sites[1], support=support),
                *scope.sites[2:],
            ),
        )
        result = json.loads(
            evaluate_final(
                typed_policy_fixture(changed), scope=changed, rows=rows
            ).canonical_result_json
        )
        assert result["status"] == "passed"
        assert result["row_statuses"] == expected["row_statuses"]
        assert result["cells"] == expected["cells"]
        assert result["paired_evidence"] == expected["paired_evidence"]
        assert all(
            cell["requested_records"] == cell["paired_scored_groups"] == 6
            for cell in result["cells"]
        )


@pytest.mark.parametrize("kind", ["near", "missing", "time"])
def test_baseline_consumed_training_support_still_constrains_the_pair(
    kind: str,
) -> None:
    scope = scope_fixture()
    support = scope.sites[2].support
    assert support is not None
    if kind == "missing":
        support = None
    elif kind == "time":
        support = replace(support, older_bp=101)
    scope = replace(
        scope,
        sites=(
            scope.sites[0],
            replace(scope.sites[1], support=support),
            *scope.sites[2:],
        ),
    )
    rows = tuple(
        _with_fit_inputs(row, ("p0",) if row.model_id != "training_mean" else ("p1",))
        for row in typed_rows_fixture(scope)
    )
    result = json.loads(
        evaluate_final(
            typed_policy_fixture(scope), scope=scope, rows=rows
        ).canonical_result_json
    )
    reason = {
        "near": "spatial_buffer_violation",
        "missing": "missing_training_support",
        "time": "incompatible_training_time_support",
    }[kind]
    assert any(row["status"] == reason for row in result["row_statuses"])
    assert all(cell["requested_records"] == 6 for cell in result["cells"])
    assert all(
        cell["paired_scored_groups"] == (5 if kind == "near" else 0)
        for cell in result["cells"]
    )
    assert sum(row["status"] == "scored" for row in result["row_statuses"]) == (
        22 if kind == "near" else 12
    )


@pytest.mark.parametrize("channel", ["pollen:1", "vegetation:1"])
def test_transitive_observation_channel_keeps_its_training_owner_support(
    channel: str,
) -> None:
    scope = _with_channels(scope_fixture())
    scope = replace(
        scope,
        sites=(
            scope.sites[0],
            replace(scope.sites[1], support=scope.sites[2].support),
            *scope.sites[2:],
        ),
        dependency_graph=tuple(
            (key, (channel,) if key == "p0" else parents)
            for key, parents in scope.dependency_graph
        ),
    )
    rows = tuple(_with_fit_inputs(row, ("p0",)) for row in rows_fixture(scope))
    result = json.loads(
        evaluate_final(
            policy_fixture(scope), scope=scope, rows=rows
        ).canonical_result_json
    )
    assert all(
        row["status"] == "spatial_buffer_violation"
        for row in result["row_statuses"]
        if row["key"][1] == "p2"
    )
    assert all(
        cell["requested_records"] == 6 and cell["paired_scored_groups"] == 5
        for cell in result["cells"]
    )


def test_shared_channel_checks_every_training_owner_without_losing_aliases() -> None:
    scope = scope_fixture()
    scope = replace(
        scope,
        sites=(
            scope.sites[0],
            replace(
                scope.sites[1],
                group_id="g0",
                block_id="b0",
                support=scope.sites[2].support,
            ),
            *scope.sites[2:],
        ),
        folds=(replace(scope.folds[0], train_group_ids=("g0",)),),
    )
    scope = _with_channels(scope)
    shared = PollenChannel("shared-training-pollen", "c" * 64)
    scope = replace(
        scope,
        observation_channels=tuple(
            replace(item, pollen_channels=(*item.pollen_channels, shared))
            if item.record_id in {"p0", "p1"}
            else item
            for item in reversed(scope.observation_channels)
        ),
        dependency_graph=(*scope.dependency_graph, (shared.input_id, ())),
    )
    rows = tuple(
        _with_fit_inputs(row, (shared.input_id,)) for row in rows_fixture(scope)
    )
    result = json.loads(
        evaluate_final(
            policy_fixture(scope), scope=scope, rows=rows
        ).canonical_result_json
    )
    assert all(
        row["status"] == "spatial_buffer_violation"
        for row in result["row_statuses"]
        if row["key"][1] == "p2"
    )
    assert all(cell["paired_scored_groups"] == 5 for cell in result["cells"])


@pytest.mark.parametrize("used", [False, True])
def test_external_observed_support_only_constrains_its_consumers(used: bool) -> None:
    scope = scope_fixture()
    support = scope.sites[2].support
    assert support is not None
    external = ExternalInput("external-observed", "observed_source", "e" * 64, support)
    scope = replace(
        scope,
        external_inputs=(external,),
        dependency_graph=(*scope.dependency_graph, (external.input_id, ())),
    )
    rows = tuple(
        _with_fit_inputs(row, ("p0", external.input_id) if used else ("p0",))
        for row in rows_fixture(scope)
    )
    result = json.loads(
        evaluate_final(
            policy_fixture(scope), scope=scope, rows=rows
        ).canonical_result_json
    )
    assert result["status"] == ("failed" if used else "passed")
    assert all(
        cell["requested_records"] == 6
        and cell["paired_scored_groups"] == (5 if used else 6)
        for cell in result["cells"]
    )


def test_separate_target_success_keeps_independent_denominators() -> None:
    scope = scope_fixture()
    rows = rows_fixture(scope)
    policy = policy_fixture(scope)
    result = evaluate_final(policy, scope=scope, rows=rows)
    assert scoring._evaluate_final_ledger(policy, scope=scope, rows=rows) == result
    payload = json.loads(result.canonical_result_json)
    assert result.status == "passed"
    assert {cell["target"] for cell in payload["cells"]} == {
        "vegetation_cover",
        "pollen_composition",
    }
    assert all(cell["paired_scored_groups"] == 6 for cell in payload["cells"])
    assert payload["scientific_approval_granted"] is False
    assert payload["schema_version"] == "pollenomics-final-evaluation-result.v4"
    assert all("model_fit_sha256" in row for row in payload["paired_evidence"])


def test_typed_sources_emit_v5_without_fitted_baseline_aliases() -> None:
    scope = scope_fixture()
    policy, rows = typed_policy_fixture(scope), typed_rows_fixture(scope)
    result = evaluate_final(policy, scope=scope, rows=rows)
    payload = json.loads(result.canonical_result_json)
    assert payload["schema_version"] == "pollenomics-final-evaluation-result.v5"
    for row in payload["paired_evidence"]:
        assert row["model_source"]["kind"] == "fitted_spatial"
        assert row["baseline_source"]["kind"] == (
            "admitted_reconstruction_training_mean"
        )
        assert not any("fit_sha256" in key for key in row)
        assert {"model_input_ids", "baseline_input_ids"} <= set(row)


def test_typed_and_legacy_prediction_rows_cannot_share_one_result() -> None:
    scope = scope_fixture()
    policy, rows = typed_policy_fixture(scope), typed_rows_fixture(scope)
    legacy = bind_prediction(
        replace(
            rows[0],
            prediction_sha256=None,
            prediction_manifest_json=None,
            source_model=None,
        )
    )
    with pytest.raises(ValidationRefusal, match="cannot mix"):
        evaluate_final(policy, scope=scope, rows=(legacy, *rows[1:]))


def test_outcome_perturbation_changes_only_scores_and_not_frozen_predictions() -> None:
    scope = scope_fixture()
    rows = rows_fixture(scope)
    policy = policy_fixture(scope)
    changed = tuple(
        replace(row, observation=(("a", 0.1), ("b", 0.9)))
        if row.target == "vegetation_cover"
        else row
        for row in rows
    )
    assert [r.prediction_sha256 for r in changed] == [r.prediction_sha256 for r in rows]
    result = json.loads(
        evaluate_final(policy, scope=scope, rows=changed).canonical_result_json
    )
    assert {x["target"]: x["status"] for x in result["cells"]} == {
        "vegetation_cover": "failed",
        "pollen_composition": "passed",
    }


@pytest.mark.parametrize(
    "mutation",
    [
        "missing_row",
        "duplicate",
        "changed_prediction",
        "late_prediction",
        "fit_leakage",
        "observation_mismatch",
    ],
)
def test_anti_leak_and_inventory_refusals(mutation: str) -> None:
    scope = scope_fixture()
    rows = rows_fixture(scope)
    if mutation == "missing_row":
        rows = rows[:-1]
    elif mutation == "duplicate":
        rows = (*rows, rows[0])
    elif mutation == "changed_prediction":
        rows = (replace(rows[0], prediction=(("a", 0.7), ("b", 0.3))), *rows[1:])
    elif mutation == "late_prediction":
        rows = (
            bind_prediction(replace(rows[0], prediction_frozen_at=ACCESS)),
            *rows[1:],
        )
    elif mutation == "fit_leakage":
        rows = (
            bind_prediction(replace(rows[0], fit_input_ids=("p0", "p2"))),
            *rows[1:],
        )
    else:
        rows = (replace(rows[0], observation=(("a", 0.7), ("b", 0.3))), *rows[1:])
    with pytest.raises(ValidationRefusal):
        evaluate_final(policy_fixture(scope), scope=scope, rows=rows)


def test_missing_is_not_zero_and_required_interval_is_not_bootstrap() -> None:
    scope = scope_fixture()
    rows = rows_fixture(scope)
    policy = policy_fixture(scope)
    missing = tuple(
        replace(row, observation=(("a", None), ("b", 4)))
        if row.target == "pollen_composition"
        else row
        for row in rows
    )
    result = json.loads(
        evaluate_final(policy, scope=scope, rows=missing).canonical_result_json
    )
    assert result["cells"][1]["status"] == "ineligible"
    no_intervals = tuple(bind_prediction(replace(row, interval=None)) for row in rows)
    assert evaluate_final(policy, scope=scope, rows=no_intervals).status == "ineligible"


def test_zero_count_total_has_distinct_missing_status() -> None:
    scope = scope_fixture()
    rows = tuple(
        replace(row, observation=(("a", 0), ("b", 0)))
        if row.target == "pollen_composition"
        else row
        for row in rows_fixture(scope)
    )
    result = json.loads(
        evaluate_final(
            policy_fixture(scope), scope=scope, rows=rows
        ).canonical_result_json
    )
    assert any(x["status"] == "zero_total_count" for x in result["row_statuses"])
    assert result["cells"][1]["paired_scored_groups"] == 0


def test_buffer_uses_unrounded_wgs84_distance_and_support_refusals() -> None:
    scope = scope_fixture()
    payload = policy_payload(scope)
    payload["minimum_buffer_m"] = 4_000_000
    policy = validate_evaluation_policy(
        payload, scope=scope, first_test_access_at=ACCESS
    )
    result = json.loads(
        evaluate_final(
            policy, scope=scope, rows=rows_fixture(scope)
        ).canonical_result_json
    )
    assert result["status"] == "ineligible"
    assert all(
        x["status"] == "spatial_buffer_violation" for x in result["row_statuses"]
    )


def test_local_pollen_available_supports_only_independent_vegetation() -> None:
    scope = scope_fixture()
    scope = replace(
        scope,
        observation_channels=tuple(
            ObservationChannels(
                site.record_id,
                site.group_id,
                (PollenChannel(site.pollen_observation_id, "a" * 64),),
                (site.vegetation_observation_id,),
            )
            for site in scope.sites
        ),
        dependency_graph=(
            *scope.dependency_graph,
            *((site.pollen_observation_id, ()) for site in scope.sites),
        ),
    )
    payload = policy_payload(scope)
    payload["cells"] = payload["cells"][:1]
    payload["cells"][0]["experiment"] = "local_pollen_available"
    policy = validate_evaluation_policy(
        payload, scope=scope, first_test_access_at=ACCESS
    )
    rows = tuple(
        bind_prediction(
            replace(
                row,
                experiment="local_pollen_available",
                fit_input_ids=(*row.fit_input_ids, "pollen:" + row.record_id[1:]),
                observed_pollen=ObservedPollenAdmission(
                    row.record_id,
                    "g" + row.record_id[1:],
                    (PollenChannel("pollen:" + row.record_id[1:], "a" * 64),),
                ),
            )
        )
        for row in rows_fixture(scope)
        if row.target == "vegetation_cover"
    )
    assert evaluate_final(policy, scope=scope, rows=rows).status == "passed"


def test_frozen_taxon_universe_prevents_dropping_a_dominant_taxon() -> None:
    scope = scope_fixture()
    rows = tuple(
        bind_prediction(
            replace(
                row,
                prediction=(("a", 1.0),),
                observation=(("a", 1.0 if row.target == "vegetation_cover" else 10),),
                interval=None,
            )
        )
        for row in rows_fixture(scope)
    )
    result = json.loads(
        evaluate_final(
            policy_fixture(scope), scope=scope, rows=rows
        ).canonical_result_json
    )
    assert result["status"] == "ineligible"
    assert all(
        row["status"] == "prediction_failed_taxon_denominator"
        for row in result["row_statuses"]
    )
    assert all(cell["failed_prediction_groups"] == 6 for cell in result["cells"])


@pytest.mark.parametrize("typed", [False, True])
@pytest.mark.parametrize("model_is_bad", [False, True])
@pytest.mark.parametrize("defect", ["missing_taxon", "invalid_composition"])
@pytest.mark.parametrize("failure_budget,exclusion_budget", [(0.0, 0.2), (0.2, 0.0)])
def test_prediction_failure_and_missing_outcome_consume_separate_budgets(
    typed: bool,
    model_is_bad: bool,
    defect: str,
    failure_budget: float,
    exclusion_budget: float,
) -> None:
    scope = scope_fixture()
    policy = policy_payload(scope)
    if typed:
        for cell in policy["cells"]:
            cell["model_id"] = FITTED_METHOD
            cell["baseline_id"] = TRAINING_MEAN_METHOD
    for cell in policy["cells"]:
        cell["maximum_prediction_failure_fraction"] = failure_budget
        cell["maximum_exclusion_fraction"] = exclusion_budget
    checked = validate_evaluation_policy(
        policy, scope=scope, first_test_access_at=ACCESS
    )
    rows = typed_rows_fixture(scope) if typed else rows_fixture(scope)
    model = policy["cells"][0]["model_id"]
    baseline = policy["cells"][0]["baseline_id"]
    bad_model = model if model_is_bad else baseline
    changed = []
    for row in rows:
        if row.record_id == "p2" and row.target == "vegetation_cover":
            row = replace(row, observation=None)
            if row.model_id == bad_model:
                prediction = (
                    (("a", 1.0),)
                    if defect == "missing_taxon"
                    else (("a", 0.8), ("b", 0.8))
                )
                row = _with_fit_inputs(
                    replace(row, prediction=prediction), row.fit_input_ids
                )
        changed.append(row)
    result = json.loads(
        evaluate_final(checked, scope=scope, rows=tuple(changed)).canonical_result_json
    )
    cell = next(
        cell for cell in result["cells"] if cell["target"] == "vegetation_cover"
    )
    assert cell["status"] == "failed"
    assert cell["requested_independent_groups"] == 6
    assert cell["failed_prediction_groups"] == 1
    assert cell["excluded_or_unpaired_groups"] == 1
    assert cell["criteria"]["maximum_prediction_failure_fraction"] == (
        failure_budget > 0
    )
    assert cell["criteria"]["maximum_exclusion_fraction"] == (exclusion_budget > 0)
    bad = next(
        item
        for item in result["row_statuses"]
        if item["key"][1] == "p2"
        and item["key"][3] == "vegetation_cover"
        and item["key"][4] == bad_model
    )
    assert bad["status"] == "missing_observation"
    assert bad["prediction_failure"] == (
        "prediction_failed_taxon_denominator"
        if defect == "missing_taxon"
        else "prediction_failed_invalid_output"
    )


def test_valid_prediction_with_missing_outcome_uses_only_exclusion_budget() -> None:
    scope = scope_fixture()
    policy = policy_payload(scope)
    for cell in policy["cells"]:
        cell["maximum_exclusion_fraction"] = 0.2
    checked = validate_evaluation_policy(
        policy, scope=scope, first_test_access_at=ACCESS
    )
    rows = tuple(
        replace(row, observation=None)
        if row.record_id == "p2" and row.target == "vegetation_cover"
        else row
        for row in rows_fixture(scope)
    )
    result = json.loads(
        evaluate_final(checked, scope=scope, rows=rows).canonical_result_json
    )
    cell = next(
        cell for cell in result["cells"] if cell["target"] == "vegetation_cover"
    )
    assert cell["status"] == "passed"
    assert cell["failed_prediction_groups"] == 0
    assert cell["excluded_or_unpaired_groups"] == 1
    assert cell["criteria"]["maximum_prediction_failure_fraction"]
    assert cell["criteria"]["maximum_exclusion_fraction"]


def test_freeze_adapter_refuses_outcomes_or_existing_bindings() -> None:
    from bijux_pollenomics.analysis.lra_validation.evaluation.api import (
        freeze_evaluation_prediction,
    )

    row = rows_fixture(scope_fixture())[0]
    with pytest.raises(ValidationRefusal):
        freeze_evaluation_prediction(row)
    unbound = replace(
        row,
        observation=None,
        prediction_sha256=None,
        prediction_manifest_json=None,
        prediction_frozen_at=None,
    )
    frozen = freeze_evaluation_prediction(unbound)
    assert frozen.prediction_sha256 is not None
    assert frozen.prediction_frozen_at is not None
    assert frozen.observation is None
    with pytest.raises(ValidationRefusal):
        freeze_evaluation_prediction(frozen)


def test_mismatched_temporal_or_footprint_support_remains_excluded() -> None:
    scope = scope_fixture()
    original = rows_fixture(scope)
    for kind in ("time", "footprint"):
        changed = []
        for row in original:
            assert row.observation_support is not None
            support = (
                replace(row.observation_support, older_bp=101)
                if kind == "time"
                else replace(row.observation_support, footprint_sha256="f" * 64)
            )
            changed.append(replace(row, observation_support=support))
        result = json.loads(
            evaluate_final(
                policy_fixture(scope), scope=scope, rows=tuple(changed)
            ).canonical_result_json
        )
        assert result["status"] == "ineligible"
        assert all(
            row["status"] == "unsupported_observation_support"
            for row in result["row_statuses"]
        )


def test_required_subgroup_has_its_own_denominator_floor() -> None:
    scope = scope_fixture()
    payload = policy_payload(scope)
    payload["cells"][0]["minimum_sites"] = 7
    policy = validate_evaluation_policy(
        payload, scope=scope, first_test_access_at=ACCESS
    )
    result = json.loads(
        evaluate_final(
            policy, scope=scope, rows=rows_fixture(scope)
        ).canonical_result_json
    )
    assert result["cells"][0]["status"] == "ineligible"
    assert result["cells"][1]["status"] == "passed"


def test_modeled_hyde_or_published_reconstruction_is_not_measured_truth() -> None:
    scope = scope_fixture()
    for kind in ("modeled_land_use", "published_reconstruction"):
        rows = tuple(
            replace(row, observation_kind=kind)
            if row.target == "vegetation_cover"
            else row
            for row in rows_fixture(scope)
        )
        with pytest.raises(ValidationRefusal, match="not independent observed"):
            evaluate_final(policy_fixture(scope), scope=scope, rows=rows)


@pytest.mark.parametrize(
    "mutation",
    [
        "latent",
        "no_observation_process",
        "wrong_nominal",
        "bad_bounds",
        "missing_taxon",
    ],
)
def test_interval_semantics_are_checked_before_coverage(mutation: str) -> None:
    scope = scope_fixture()
    rows = rows_fixture(scope)
    row = rows[0]
    assert row.interval is not None
    if mutation == "latent":
        interval = replace(row.interval, uncertainty_kind="latent_composition")
    elif mutation == "no_observation_process":
        interval = replace(row.interval, propagated_sources=("PPE_only",))
    elif mutation == "wrong_nominal":
        interval = replace(row.interval, nominal_coverage=0.95)
    elif mutation == "bad_bounds":
        interval = replace(row.interval, limits=(("a", -0.1, 1), ("b", 0, 1)))
    else:
        interval = replace(row.interval, limits=(("a", 0, 1),))
    changed = (bind_prediction(replace(row, interval=interval)), *rows[1:])
    with pytest.raises(ValidationRefusal):
        evaluate_final(policy_fixture(scope), scope=scope, rows=changed)


def test_external_regional_source_participates_in_buffer_closure() -> None:
    from bijux_pollenomics.analysis.lra_validation.evaluation.api import ExternalInput

    scope = scope_fixture()
    target = scope.sites[2]
    assert target.support is not None
    external = ExternalInput(
        "external-regional-pollen", "observed_source", "e" * 64, target.support
    )
    scope = replace(
        scope,
        external_inputs=(external,),
        dependency_graph=(*scope.dependency_graph, (external.input_id, ())),
    )
    rows = tuple(
        bind_prediction(
            replace(row, fit_input_ids=(*row.fit_input_ids, external.input_id))
        )
        for row in rows_fixture(scope)
    )
    result = json.loads(
        evaluate_final(
            policy_fixture(scope), scope=scope, rows=rows
        ).canonical_result_json
    )
    assert all(
        row["status"] == "spatial_buffer_violation"
        for row in result["row_statuses"]
        if row["key"][1] == "p2"
    )
    assert result["status"] == "failed"


def test_renamed_regional_derivative_does_not_cleanse_heldout_ancestry() -> None:
    from bijux_pollenomics.analysis.lra_validation.evaluation.api import ExternalInput

    scope = scope_fixture()
    external = ExternalInput(
        "renamed-regional-estimate", "training_derived_product", "e" * 64, None
    )
    scope = replace(
        scope,
        external_inputs=(external,),
        dependency_graph=(*scope.dependency_graph, (external.input_id, ("p2",))),
    )
    rows = tuple(
        bind_prediction(replace(row, fit_input_ids=(external.input_id,)))
        for row in rows_fixture(scope)
    )
    with pytest.raises(ValidationRefusal, match="Withheld record"):
        evaluate_final(policy_fixture(scope), scope=scope, rows=rows)


def test_duplicate_key_or_noncanonical_prediction_bytes_refuse() -> None:
    scope = scope_fixture()
    rows = rows_fixture(scope)
    assert rows[0].prediction_manifest_json is not None
    changed = replace(
        rows[0], prediction_manifest_json=rows[0].prediction_manifest_json + " "
    )
    with pytest.raises(ValidationRefusal, match="Frozen prediction bytes"):
        evaluate_final(policy_fixture(scope), scope=scope, rows=(changed, *rows[1:]))


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("longitude", 40.0),
        ("latitude", 60.0),
        ("radius_m", 1000.0),
        ("coordinate_uncertainty_m", 100.0),
    ],
)
def test_shared_footprint_hash_cannot_override_contradictory_support(
    field: str, value: float
) -> None:
    scope = scope_fixture()
    rows = []
    for row in rows_fixture(scope):
        assert row.observation_support is not None
        rows.append(
            replace(
                row,
                observation_support=replace(
                    row.observation_support, **dict[str, Any]({field: value})
                ),
            )
        )
    result = json.loads(
        evaluate_final(
            policy_fixture(scope), scope=scope, rows=tuple(rows)
        ).canonical_result_json
    )
    assert result["status"] == "ineligible"
    assert all(
        row["status"] == "unsupported_observation_support"
        for row in result["row_statuses"]
    )


def test_evaluator_uses_shared_geographic_support_arithmetic() -> None:
    from bijux_pollenomics.analysis.lra_validation.evaluation.scoring import _distance
    from bijux_pollenomics.analysis.lra_validation.spatial.support import (
        support_separation,
    )

    scope = scope_fixture()
    target, training = scope.sites[2].support, scope.sites[0].support
    assert target is not None and training is not None
    target = replace(target, radius_m=37, coordinate_uncertainty_m=11)
    training = replace(training, radius_m=41, coordinate_uncertainty_m=13)
    assert (
        _distance(target, training)
        == support_separation(target, training).lower_bound_m
    )


@pytest.mark.parametrize("typed", [False, True])
def test_legacy_replay_keeps_historical_missing_outcome_precedence(typed: bool) -> None:
    scope = scope_fixture()
    policy = typed_policy_fixture(scope) if typed else policy_fixture(scope)
    rows = typed_rows_fixture(scope) if typed else rows_fixture(scope)
    changed = []
    for row in rows:
        if row.record_id == "p2" and row.target == "vegetation_cover":
            row = replace(row, observation=None)
            if row.model_id == policy.cells[0].model_id:
                row = _with_fit_inputs(
                    replace(row, prediction=((scope.taxa[0], 1.0),)), row.fit_input_ids
                )
        changed.append(row)
    prior = scoring._evaluate_final_ledger(
        policy, scope=scope, rows=tuple(changed), legacy=True
    )
    current = evaluate_final(policy, scope=scope, rows=tuple(changed))
    old = json.loads(prior.canonical_result_json)
    new = json.loads(current.canonical_result_json)
    assert (
        old["schema_version"]
        == f"pollenomics-final-evaluation-result.v{3 if typed else 2}"
    )
    assert (
        new["schema_version"]
        == f"pollenomics-final-evaluation-result.v{5 if typed else 4}"
    )
    previous_cell = next(
        cell for cell in old["cells"] if cell["target"] == "vegetation_cover"
    )
    current_cell = next(
        cell for cell in new["cells"] if cell["target"] == "vegetation_cover"
    )
    assert previous_cell["failed_prediction_groups"] == 0
    assert current_cell["failed_prediction_groups"] == 1
    assert (
        previous_cell["excluded_or_unpaired_groups"]
        == current_cell["excluded_or_unpaired_groups"]
        == 1
    )


def test_evaluator_refuses_buffer_above_represented_separation() -> None:
    from bijux_pollenomics.analysis.lra_validation.spatial.support import (
        support_separation,
    )

    scope = scope_fixture()
    first, target = scope.sites[0].support, scope.sites[2].support
    assert first is not None and target is not None
    first = replace(
        first, latitude=0.0, longitude=0.0, radius_m=13.1, coordinate_uncertainty_m=2.2
    )
    target = replace(
        target, latitude=0.0, longitude=1.0, radius_m=17.3, coordinate_uncertainty_m=3.4
    )
    scope = replace(
        scope,
        sites=(
            replace(scope.sites[0], support=first),
            scope.sites[1],
            replace(scope.sites[2], support=target),
            *scope.sites[3:],
        ),
    )
    distance = support_separation(target, first).lower_bound_m
    declaration = policy_payload(scope)
    declaration["minimum_buffer_m"] = math.nextafter(distance, math.inf)
    policy = validate_evaluation_policy(
        declaration, scope=scope, first_test_access_at=ACCESS
    )
    rows = tuple(_with_fit_inputs(row, ("p0",)) for row in rows_fixture(scope))
    result = json.loads(
        evaluate_final(policy, scope=scope, rows=rows).canonical_result_json
    )
    assert all(
        row["status"] == "spatial_buffer_violation"
        for row in result["row_statuses"]
        if row["key"][1] == "p2"
    )


@pytest.mark.parametrize("offset", ["earlier", "later", "equal"])
def test_freeze_is_compared_as_an_instant_across_london_clock_fold(offset: str) -> None:
    london = ZoneInfo("Europe/London")
    access = datetime(
        2020, 10, 25, 1, 10, tzinfo=london, fold=1 if offset == "earlier" else 0
    )
    freeze = {
        "earlier": datetime(2020, 10, 25, 1, 50, tzinfo=london, fold=0),
        "later": datetime(2020, 10, 25, 1, 5, tzinfo=london, fold=1),
        "equal": access.astimezone(UTC),
    }[offset]
    scope = scope_fixture()
    policy = validate_evaluation_policy(
        policy_payload(scope), scope=scope, first_test_access_at=access
    )
    for instant in (freeze, freeze.astimezone(UTC)):
        rows = tuple(
            bind_prediction(replace(row, prediction_frozen_at=instant))
            for row in rows_fixture(scope)
        )
        if offset == "earlier":
            assert evaluate_final(policy, scope=scope, rows=rows).status == "passed"
        else:
            with pytest.raises(ValidationRefusal, match="freeze must precede"):
                evaluate_final(policy, scope=scope, rows=rows)


@pytest.mark.parametrize(
    ("prediction", "passes"),
    [
        ((0.5499999999999999, 0.4500000000000001), False),
        ((0.55, 0.45), True),
        ((0.5500000000000002, 0.4499999999999998), True),
    ],
)
def test_exact_inclusive_mae_threshold_and_neighbors(
    prediction: tuple[float, float], passes: bool
) -> None:
    scope = scope_fixture()
    declaration = policy_payload(scope)
    for cell in declaration["cells"]:
        cell["maximum_mae_pp"] = 5
    policy = validate_evaluation_policy(
        declaration, scope=scope, first_test_access_at=ACCESS
    )
    rows = tuple(
        bind_prediction(
            replace(row, prediction=tuple(zip(("a", "b"), prediction, strict=True)))
        )
        if row.model_id == "model"
        else row
        for row in rows_fixture(scope)
    )
    result = json.loads(
        evaluate_final(policy, scope=scope, rows=rows).canonical_result_json
    )
    assert all(cell["criteria"]["maximum_mae"] is passes for cell in result["cells"])


def test_conditional_interval_cannot_score_the_same_fractions_at_new_counting_effort() -> (
    None
):
    scope = scope_fixture()
    bound = []
    for row in rows_fixture(scope):
        if row.target == "pollen_composition" and row.interval is not None:
            row = bind_prediction(
                replace(row, interval=replace(row.interval, conditioning_effort=10))
            )
        bound.append(row)
    rows = tuple(bound)
    assert (
        evaluate_final(policy_fixture(scope), scope=scope, rows=rows).status == "passed"
    )
    doubled = tuple(
        replace(row, observation=(("a", 12), ("b", 8)))
        if row.target == "pollen_composition"
        else row
        for row in rows
    )
    with pytest.raises(ValidationRefusal, match="Observed counting effort differs"):
        evaluate_final(policy_fixture(scope), scope=scope, rows=doubled)


@pytest.mark.parametrize(
    "tolerance, passes", [(0.2, True), (math.nextafter(0.2, 0), False)]
)
def test_exact_coverage_boundary_uses_the_declared_tolerance(
    tolerance: float, passes: bool
) -> None:
    scope = scope_fixture()
    declaration = policy_payload(scope)
    for cell in declaration["cells"]:
        cell["coverage_tolerance"] = tolerance
    policy = validate_evaluation_policy(
        declaration, scope=scope, first_test_access_at=ACCESS
    )
    result = json.loads(
        evaluate_final(
            policy, scope=scope, rows=rows_fixture(scope)
        ).canonical_result_json
    )
    assert all(cell["predictive_coverage"] == 1 for cell in result["cells"])
    assert all(
        cell["criteria"]["predictive_coverage"] is passes for cell in result["cells"]
    )
