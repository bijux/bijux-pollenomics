"""Independent-unit bootstrap retains paired draws and refuses CV pseudo-replication."""

from __future__ import annotations

from dataclasses import replace
from functools import partial
import json
from types import SimpleNamespace

import pytest

from bijux_pollenomics.analysis.lra_validation.contracts import (
    ValidationRefusal,
    canonical_json,
    manifest_sha256,
)
from bijux_pollenomics.analysis.lra_validation.evaluation.api import (
    evaluate_final,
    resample_independent_units,
)
from bijux_pollenomics.analysis.lra_validation.evaluation.contracts import (
    EvaluationResult,
)
from bijux_pollenomics.analysis.lra_validation.evaluation.observation_product.scoring import (
    _retain_source_terminals,
)
from bijux_pollenomics.analysis.lra_validation.evaluation.scoring import (
    _evaluate_authenticated_final,
)

from .support import (
    bind_prediction,
    policy_fixture,
    rows_fixture,
    scope_fixture,
    typed_policy_fixture,
    typed_rows_fixture,
)


def _generic_result(result: EvaluationResult, version: str = "v3") -> EvaluationResult:
    payload = json.loads(result.canonical_result_json)
    payload["schema_version"] = f"pollenomics-final-evaluation-result.{version}"
    for row in payload["paired_evidence"]:
        row["model_source"] = {
            "kind": "fitted_spatial",
            "sha256": row.pop("model_fit_sha256"),
        }
        row["baseline_source"] = {
            "kind": "admitted_reconstruction_training_mean",
            "sha256": row.pop("baseline_fit_sha256"),
        }
        row["model_input_ids"] = row.pop("model_fit_input_ids")
        row["baseline_input_ids"] = row.pop("baseline_fit_input_ids")
    return replace(
        result,
        canonical_result_json=canonical_json(payload),
        result_sha256=manifest_sha256(payload),
    )


def test_fixed_external_cohort_keeps_shared_deterministic_draws() -> None:
    scope = scope_fixture()
    result = evaluate_final(
        policy_fixture(scope), scope=scope, rows=rows_fixture(scope)
    )
    first = resample_independent_units(
        result,
        scope=scope,
        policy=policy_fixture(scope),
        cell_id="vegetation_cover",
        unit="site",
        resamples=100,
        seed=17,
        confidence_level=0.8,
    )
    assert first == resample_independent_units(
        result,
        scope=scope,
        policy=policy_fixture(scope),
        cell_id="vegetation_cover",
        unit="site",
        resamples=100,
        seed=17,
        confidence_level=0.8,
    )
    assert first["independent_unit_count"] == 6
    assert first["predictive_interval"] is False
    assert first["population_coverage_verified"] is False
    assert isinstance(first["draws"], tuple)
    assert len(first["draws"]) == 100


@pytest.mark.parametrize("version", ["v3", "v5"])
def test_generic_result_resamples_without_fitted_baseline_aliases(version: str) -> None:
    scope = scope_fixture()
    legacy = evaluate_final(
        policy_fixture(scope), scope=scope, rows=rows_fixture(scope)
    )
    result = _generic_result(legacy, version)
    receipt = resample_independent_units(
        result,
        scope=scope,
        policy=policy_fixture(scope),
        cell_id="vegetation_cover",
        unit="site",
        resamples=10,
        seed=17,
        confidence_level=0.8,
    )
    assert receipt["result_sha256"] == result.result_sha256
    payload = json.loads(result.canonical_result_json)
    assert not any(
        "fit_sha256" in key for row in payload["paired_evidence"] for key in row
    )


def test_record_specific_local_source_is_not_a_fixed_model_cohort() -> None:
    scope = scope_fixture()
    generic = _generic_result(
        evaluate_final(policy_fixture(scope), scope=scope, rows=rows_fixture(scope))
    )
    payload = json.loads(generic.canonical_result_json)
    for cell in payload["cells"]:
        if cell["cell_id"] == "vegetation_cover":
            cell["experiment"] = "local_pollen_available"
    for row in payload["paired_evidence"]:
        if row["cell_id"] == "vegetation_cover":
            row["model_source"]["kind"] = "local_pollen_assimilation"
    from bijux_pollenomics.analysis.lra_validation.evaluation.policy import (
        validate_evaluation_policy,
    )

    from .support import ACCESS, policy_payload

    declaration = policy_payload(scope)
    declaration["cells"][0]["experiment"] = "local_pollen_available"
    local_policy = validate_evaluation_policy(
        declaration, scope=scope, first_test_access_at=ACCESS
    )
    payload["policy_sha256"] = local_policy.policy_sha256
    local = replace(
        generic,
        canonical_result_json=canonical_json(payload),
        result_sha256=manifest_sha256(payload),
    )
    with pytest.raises(ValidationRefusal, match="not a fixed-model cohort"):
        resample_independent_units(
            local,
            scope=scope,
            policy=local_policy,
            cell_id="vegetation_cover",
            unit="site",
            resamples=10,
            seed=1,
            confidence_level=0.8,
        )


@pytest.mark.parametrize(
    "mutation", ["legacy_alias", "wrong_kind", "changed_source", "outcome_field"]
)
def test_generic_v3_source_identity_mutations_refuse(mutation: str) -> None:
    scope = scope_fixture()
    result = _generic_result(
        evaluate_final(policy_fixture(scope), scope=scope, rows=rows_fixture(scope))
    )
    payload = json.loads(result.canonical_result_json)
    row = payload["paired_evidence"][0]
    if mutation == "legacy_alias":
        row["baseline_fit_sha256"] = "b" * 64
    elif mutation == "wrong_kind":
        row["baseline_source"]["kind"] = "fitted_spatial"
    elif mutation == "changed_source":
        row["model_source"]["sha256"] = "c" * 64
    else:
        row["observed_pollen_channel"] = {"a": 6, "b": 4}
    changed = replace(
        result,
        canonical_result_json=canonical_json(payload),
        result_sha256=manifest_sha256(payload),
    )
    with pytest.raises(ValidationRefusal):
        resample_independent_units(
            changed,
            scope=scope,
            policy=policy_fixture(scope),
            cell_id="vegetation_cover",
            unit="site",
            resamples=10,
            seed=17,
            confidence_level=0.8,
        )


def test_taxa_and_repeated_samples_do_not_inflate_units() -> None:
    scope = scope_fixture()
    result = evaluate_final(
        policy_fixture(scope), scope=scope, rows=rows_fixture(scope)
    )
    receipt = resample_independent_units(
        result,
        scope=scope,
        policy=policy_fixture(scope),
        cell_id="vegetation_cover",
        unit="block",
        resamples=10,
        seed=3,
        confidence_level=0.8,
    )
    assert receipt["independent_unit_count"] == 6
    assert isinstance(receipt["unit_group_sums"], dict)
    assert set(receipt["unit_group_sums"]) == {f"b{i}" for i in range(2, 8)}


def test_noncommon_fitted_models_refuse_even_with_six_test_sites() -> None:
    scope = scope_fixture()
    rows = rows_fixture(scope)
    rows = (bind_prediction(replace(rows[0], fitted_model_sha256="c" * 64)), *rows[1:])
    result = evaluate_final(policy_fixture(scope), scope=scope, rows=rows)
    with pytest.raises(ValidationRefusal, match="same fixed"):
        resample_independent_units(
            result,
            scope=scope,
            policy=policy_fixture(scope),
            cell_id="vegetation_cover",
            unit="site",
            resamples=10,
            seed=3,
            confidence_level=0.8,
        )


def test_unknown_or_ineligible_cell_and_bad_draw_declarations_refuse() -> None:
    scope = scope_fixture()
    result = evaluate_final(
        policy_fixture(scope), scope=scope, rows=rows_fixture(scope)
    )
    with pytest.raises(ValidationRefusal):
        resample_independent_units(
            result,
            scope=scope,
            policy=policy_fixture(scope),
            cell_id="absent",
            unit="site",
            resamples=10,
            seed=3,
            confidence_level=0.8,
        )
    with pytest.raises(ValidationRefusal):
        resample_independent_units(
            result,
            scope=scope,
            policy=policy_fixture(scope),
            cell_id="vegetation_cover",
            unit="site",
            resamples=True,
            seed=3,
            confidence_level=0.8,
        )


def test_bootstrap_cannot_accept_a_changed_scored_receipt() -> None:
    scope = scope_fixture()
    result = evaluate_final(
        policy_fixture(scope), scope=scope, rows=rows_fixture(scope)
    )
    payload = json.loads(result.canonical_result_json)
    payload["paired_evidence"][0]["model_mae_pp"] = 99
    changed = replace(result, canonical_result_json=json.dumps(payload))
    with pytest.raises(ValidationRefusal, match="identity"):
        resample_independent_units(
            changed,
            scope=scope,
            policy=policy_fixture(scope),
            cell_id="vegetation_cover",
            unit="site",
            resamples=10,
            seed=3,
            confidence_level=0.8,
        )


def test_unequal_blocks_preserve_the_equal_site_group_estimand() -> None:
    scope = scope_fixture()
    scope = replace(
        scope,
        sites=tuple(
            replace(site, block_id="b2") if 2 <= i < 7 else site
            for i, site in enumerate(scope.sites)
        ),
    )
    rows = tuple(
        bind_prediction(replace(row, prediction=(("a", 0.7), ("b", 0.3))))
        if row.model_id == "model" and row.record_id != "p7"
        else row
        for row in rows_fixture(scope)
    )
    result = evaluate_final(policy_fixture(scope), scope=scope, rows=rows)
    receipt = resample_independent_units(
        result,
        scope=scope,
        policy=policy_fixture(scope),
        cell_id="vegetation_cover",
        unit="block",
        resamples=100,
        seed=19,
        confidence_level=0.8,
    )
    draws = receipt["draws"]
    distribution = receipt["bootstrap_distribution"]
    assert isinstance(draws, tuple) and isinstance(distribution, dict)
    assert any(set(draw) == {"b2", "b7"} for draw in draws)
    for draw, estimate in zip(draws, distribution["model_mae_pp"], strict=True):
        expected = 50 / 6 if set(draw) == {"b2", "b7"} else 10 if draw[0] == "b2" else 0
        assert estimate == pytest.approx(expected)


def test_valid_overlapping_fold_scores_do_not_become_independent_bootstrap() -> None:
    from bijux_pollenomics.analysis.lra_validation.contracts import Fold

    scope = scope_fixture()
    second = Fold(
        "second",
        ("p2", "p3"),
        ("p0", "p1", "p4", "p5", "p6", "p7"),
        ("g2", "g3"),
        ("g0", "g1", "g4", "g5", "g6", "g7"),
    )
    scope = replace(scope, folds=(*scope.folds, second))
    rows = list(rows_fixture(scope))
    prototypes = rows[:4]
    sites = {x.record_id: x for x in scope.sites}
    for key in second.test_record_ids:
        for row in prototypes:
            rows.append(
                bind_prediction(
                    replace(
                        row,
                        fold_id="second",
                        record_id=key,
                        fit_input_ids=second.train_record_ids,
                        observation_support=sites[key].support,
                        fitted_model_sha256="d" * 64,
                    )
                )
            )
    result = evaluate_final(policy_fixture(scope), scope=scope, rows=tuple(rows))
    assert result.status == "passed"
    with pytest.raises(ValidationRefusal, match="Overlapping-fold"):
        resample_independent_units(
            result,
            scope=scope,
            policy=policy_fixture(scope),
            cell_id="vegetation_cover",
            unit="site",
            resamples=10,
            seed=3,
            confidence_level=0.8,
        )


@pytest.mark.parametrize(
    "mutation",
    ["empty", "missing_key", "unknown_record", "wrong_type", "invalid_metric"],
)
def test_rehashed_malformed_retained_ledger_refuses(mutation: str) -> None:
    from bijux_pollenomics.analysis.lra_validation.contracts import (
        canonical_json,
        manifest_sha256,
    )

    scope = scope_fixture()
    result = evaluate_final(
        policy_fixture(scope), scope=scope, rows=rows_fixture(scope)
    )
    payload = json.loads(result.canonical_result_json)
    if mutation == "empty":
        payload["paired_evidence"] = []
    elif mutation == "missing_key":
        del payload["paired_evidence"][0]["model_mae_pp"]
    elif mutation == "unknown_record":
        payload["paired_evidence"][0]["record_id"] = "unknown"
    elif mutation == "wrong_type":
        payload["paired_evidence"][0]["model_fit_input_ids"] = "p0"
    else:
        payload["paired_evidence"][0]["model_mae_pp"] = -1
    altered = replace(
        result,
        canonical_result_json=canonical_json(payload),
        result_sha256=manifest_sha256(payload),
    )
    with pytest.raises(ValidationRefusal):
        resample_independent_units(
            altered,
            scope=scope,
            policy=policy_fixture(scope),
            cell_id="vegetation_cover",
            unit="site",
            resamples=10,
            seed=3,
            confidence_level=0.8,
        )


def test_fixed_cohort_preserves_explicit_training_pollen_channel_admission() -> None:
    from bijux_pollenomics.analysis.lra_validation.channels import (
        ObservationChannels,
        PollenChannel,
    )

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
    rows = tuple(
        bind_prediction(replace(row, fit_input_ids=("pollen:0", "pollen:1")))
        for row in rows_fixture(scope)
    )
    result = evaluate_final(policy_fixture(scope), scope=scope, rows=rows)
    assert result.status == "passed"
    receipt = resample_independent_units(
        result,
        scope=scope,
        policy=policy_fixture(scope),
        cell_id="vegetation_cover",
        unit="site",
        resamples=10,
        seed=3,
        confidence_level=0.8,
    )
    assert receipt["independent_unit_count"] == 6


def _rehash(result: EvaluationResult, payload: dict) -> EvaluationResult:
    return replace(
        result,
        canonical_result_json=canonical_json(payload),
        result_sha256=manifest_sha256(payload),
    )


def _bootstrap(result: EvaluationResult, scope: object, policy: object) -> dict:
    return resample_independent_units(
        result,
        scope=scope,
        policy=policy,
        cell_id="vegetation_cover",
        unit="site",
        resamples=10,
        seed=3,
        confidence_level=0.8,
    )


@pytest.mark.parametrize("generic", [False, True])
@pytest.mark.parametrize(
    "mutation",
    [
        "training_swap",
        "omission",
        "duplicate",
        "wrong_fold",
        "malformed_fold",
        "wrong_group",
        "wrong_block",
        "gain",
        "baseline_loss",
    ],
)
def test_rehashed_roster_and_paired_loss_mutations_refuse(
    generic: bool, mutation: str
) -> None:
    scope = scope_fixture()
    policy = policy_fixture(scope)
    result = evaluate_final(policy, scope=scope, rows=rows_fixture(scope))
    if generic:
        result = _generic_result(result)
    payload = json.loads(result.canonical_result_json)
    rows = [r for r in payload["paired_evidence"] if r["cell_id"] == "vegetation_cover"]
    row = rows[0]
    if mutation == "training_swap":
        row.update(record_id="p0", group_id="g0", block_id="b0")
    elif mutation == "omission":
        payload["paired_evidence"].remove(row)
        next(c for c in payload["cells"] if c["cell_id"] == "vegetation_cover")[
            "requested_records"
        ] -= 1
    elif mutation == "duplicate":
        row.update(
            record_id=rows[1]["record_id"],
            group_id=rows[1]["group_id"],
            block_id=rows[1]["block_id"],
        )
    elif mutation == "wrong_fold":
        row["fold_id"] = "other"
    elif mutation == "malformed_fold":
        row["fold_id"] = []
    elif mutation == "wrong_group":
        row["group_id"] = "g0"
    elif mutation == "wrong_block":
        row["block_id"] = "b0"
    elif mutation == "gain":
        row["improvement_pp"] = -70.0
    else:
        row["baseline_mae_pp"] = 101.0
    with pytest.raises(ValidationRefusal):
        _bootstrap(_rehash(result, payload), scope, policy)


def test_original_policy_is_required_and_cannot_be_substituted() -> None:
    scope = scope_fixture()
    policy = policy_fixture(scope)
    result = evaluate_final(policy, scope=scope, rows=rows_fixture(scope))
    with pytest.raises(ValidationRefusal, match="original validated"):
        _bootstrap(result, scope, None)
    forged = replace(policy, cells=())
    with pytest.raises(ValidationRefusal, match="canonical"):
        _bootstrap(result, scope, forged)
    payload = json.loads(result.canonical_result_json)
    payload["policy_sha256"] = "b" * 64
    with pytest.raises(ValidationRefusal, match="identity"):
        _bootstrap(_rehash(result, payload), scope, policy)


def test_valid_subgroup_roster_is_derived_from_policy_and_scope() -> None:
    from bijux_pollenomics.analysis.lra_validation.evaluation.policy import (
        validate_evaluation_policy,
    )

    from .support import ACCESS, policy_payload

    scope = scope_fixture()
    scope = replace(
        scope,
        sites=tuple(
            replace(
                site,
                strata=("north",)
                if site.record_id in {"p2", "p3", "p4"}
                else ("south",),
            )
            for site in scope.sites
        ),
    )
    declaration = policy_payload(scope)
    declaration["cells"] = [declaration["cells"][0]]
    declaration["cells"][0]["subgroup"] = "north"
    policy = validate_evaluation_policy(
        declaration, scope=scope, first_test_access_at=ACCESS
    )
    rows = tuple(
        row
        for row in rows_fixture(scope)
        if row.target == "vegetation_cover" and row.record_id in {"p2", "p3", "p4"}
    )
    result = evaluate_final(policy, scope=scope, rows=rows)
    assert _bootstrap(result, scope, policy)["independent_unit_count"] == 3
    payload = json.loads(result.canonical_result_json)
    payload["paired_evidence"][0].update(record_id="p5", group_id="g5", block_id="b5")
    with pytest.raises(ValidationRefusal, match="complete unique scored cohort"):
        _bootstrap(_rehash(result, payload), scope, policy)


def test_gain_allows_producer_rounding_and_is_derived_from_losses() -> None:
    scope = scope_fixture()
    policy = policy_fixture(scope)
    result = evaluate_final(policy, scope=scope, rows=rows_fixture(scope))
    payload = json.loads(result.canonical_result_json)
    row = next(
        r for r in payload["paired_evidence"] if r["cell_id"] == "vegetation_cover"
    )
    model, base = 0.1, 0.3
    row["model_mae_pp"] = model * 100
    row["baseline_mae_pp"] = base * 100
    row["improvement_pp"] = (base - model) * 100
    receipt = _bootstrap(_rehash(result, payload), scope, policy)
    assert receipt["policy_sha256"] == policy.policy_sha256
    assert receipt["schema_version"] == "pollenomics-conditional-unit-bootstrap.v2"
    assert (
        receipt["unit_group_sums"][row["group_id"]]["improvement_pp"]
        == row["baseline_mae_pp"] - row["model_mae_pp"]
    )


def test_terminal_replay_refuses_consistent_but_substituted_paired_losses() -> None:
    scope = scope_fixture()
    policy = policy_fixture(scope)
    terminals = rows_fixture(scope)
    result = evaluate_final(policy, scope=scope, rows=terminals)
    bootstrap = partial(
        resample_independent_units,
        scope=scope,
        policy=policy,
        cell_id="vegetation_cover",
        unit="site",
        resamples=10,
        seed=3,
        confidence_level=0.8,
    )
    replay = bootstrap(result, terminal_rows=tuple(reversed(terminals)))
    assert replay["scored_terminal_replay"] == "evaluate-final-exact.v1"
    assert replay["schema_version"] == "pollenomics-conditional-unit-bootstrap.v3"
    metadata_only = bootstrap(result)
    assert replay["draws"] == metadata_only["draws"]
    assert replay["bootstrap_distribution"] == metadata_only["bootstrap_distribution"]

    payload = json.loads(result.canonical_result_json)
    pair = next(
        row
        for row in payload["paired_evidence"]
        if row["cell_id"] == "vegetation_cover"
    )
    pair["model_mae_pp"] += 1.0
    pair["baseline_mae_pp"] += 1.0
    changed = _rehash(result, payload)
    with pytest.raises(
        ValidationRefusal, match="differs from the supplied scored terminals"
    ):
        bootstrap(changed, terminal_rows=terminals)

    for wrong in (terminals[1:], (*terminals, terminals[0])):
        with pytest.raises(ValidationRefusal, match="Requested evidence universe"):
            bootstrap(result, terminal_rows=wrong)


@pytest.mark.parametrize("typed", [False, True])
def test_legacy_scores_keep_receipt_only_resampling(typed: bool) -> None:
    scope = scope_fixture()
    policy = typed_policy_fixture(scope) if typed else policy_fixture(scope)
    rows = typed_rows_fixture(scope) if typed else rows_fixture(scope)
    historical = _evaluate_authenticated_final(
        policy, scope=scope, rows=rows, legacy=True
    )
    assert (
        _bootstrap(historical, scope, policy)["result_sha256"]
        == historical.result_sha256
    )

    current = evaluate_final(policy, scope=scope, rows=rows)
    bootstrap = partial(
        resample_independent_units,
        scope=scope,
        policy=policy,
        cell_id="vegetation_cover",
        unit="site",
        resamples=10,
        seed=3,
        confidence_level=0.8,
        terminal_rows=rows,
    )
    assert bootstrap(current)["scored_terminal_replay"] == "evaluate-final-exact.v1"
    with pytest.raises(ValidationRefusal, match="current v4/v5 scoring profile"):
        bootstrap(historical)


def test_terminal_replay_requires_source_refinements_to_be_reproduced() -> None:
    scope = scope_fixture()
    policy = policy_fixture(scope)
    attachments = tuple(
        SimpleNamespace(
            row=replace(row, observation=None)
            if row.target == "pollen_composition" and row.record_id == "p2"
            else row,
            observation_status="refused"
            if row.target == "pollen_composition" and row.record_id == "p2"
            else "available",
        )
        for row in rows_fixture(scope)
    )
    terminals = tuple(value.row for value in attachments)
    generic = evaluate_final(policy, scope=scope, rows=terminals)
    refined = _retain_source_terminals(generic, attachments)
    assert "refused_source" in refined.canonical_result_json
    assert _bootstrap(refined, scope, policy)["result_sha256"] == refined.result_sha256
    with pytest.raises(
        ValidationRefusal, match="differs from the supplied scored terminals"
    ):
        resample_independent_units(
            refined,
            scope=scope,
            policy=policy,
            cell_id="vegetation_cover",
            unit="site",
            resamples=10,
            seed=3,
            confidence_level=0.8,
            terminal_rows=terminals,
        )
