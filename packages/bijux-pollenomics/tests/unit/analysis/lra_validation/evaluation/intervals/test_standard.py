"""Authenticate conditional pollen intervals without opening held-out outcomes."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import shutil
from typing import Any, TypedDict, cast
from unittest.mock import Mock, patch

import pytest

from bijux_pollenomics.analysis.lra_validation.contracts import (
    ValidationRefusal,
    canonical_json,
)
from bijux_pollenomics.analysis.lra_validation.evaluation.api import (
    AUTHENTICATED_CONDITIONAL_INTERVAL_PROFILE,
    EvaluationRow,
    freeze_authenticated_pollen_interval,
    freeze_authenticated_pollen_rows,
)
from bijux_pollenomics.analysis.lra_validation.evaluation.intervals import (
    conditional as intervals,
)
from bijux_pollenomics.analysis.lra_validation.experiments import (
    ExperimentProduct,
    prepare_fitted_spatial_predictions,
    read_withheld_predictions,
)
from bijux_pollenomics.analysis.lra_validation.experiments.configuration import (
    FITTED_METHOD,
    TRAINING_MEAN_METHOD,
)
from bijux_pollenomics.analysis.lra_validation.observation_uncertainty import (
    EffortDeclaration,
    ObservationUncertaintyPlan,
    generate_pollen_observation_uncertainty,
)

from ...experiments.fitted.test_model import payload
from ...observation_uncertainty.support import rewrite


class _FreezeInputs(TypedDict):
    predictions: Path
    expected_prediction_manifest_sha256: str
    uncertainty: Path
    expected_uncertainty_manifest_sha256: str


def _store_effort(root: Path, record_id: str, effort: int) -> tuple[str, str]:
    root.mkdir(parents=True, exist_ok=True)
    path = root / f"{record_id}.json"
    path.write_text(
        canonical_json(
            {
                "schema_version": "lra-synthetic-counting-design.v1",
                "data_kind": "synthetic",
                "record_id": record_id,
                "bin_id": "test-bin",
                "planned_effort": effort,
                "effort_unit": "pollen_grains",
                "timing_declaration": "before_outcome_access",
                "declaration_provenance": "Synthetic adapter fixture, not an outcome",
            }
        )
        + "\n"
    )
    return path.name, hashlib.sha256(path.read_bytes()).hexdigest()


def _evaluation_row(source: dict[str, object], method: str) -> EvaluationRow:
    pollen = cast(dict[str, float], source["pollen_fraction"])
    model = (
        source
        if method == FITTED_METHOD
        else cast(dict[str, object], source["baseline_model_manifest"])
    )
    training_input_ids = cast(list[str], model["training_input_ids"])
    return EvaluationRow(
        fold_id=str(source["fold_id"]),
        record_id=str(source["record_id"]),
        model_id=method,
        target="pollen_composition",
        experiment="all_target_pollen_withheld",
        status="predicted",
        prediction=tuple(sorted(pollen.items())),
        observation=None,
        observation_reference_id=None,
        observation_kind=None,
        observation_support=None,
        prediction_sha256=None,
        prediction_manifest_json=None,
        fitted_model_sha256=(
            str(source["model_sha256"]) if method == FITTED_METHOD else None
        ),
        prediction_frozen_at=None,
        fit_input_ids=tuple(training_input_ids),
    )


@pytest.fixture(scope="module")
def products(
    tmp_path_factory: pytest.TempPathFactory,
) -> tuple[ExperimentProduct, ExperimentProduct, EvaluationRow]:
    thread_controls = {
        "OMP_NUM_THREADS": "1",
        "OPENBLAS_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
        "NUMEXPR_NUM_THREADS": "1",
        "VECLIB_MAXIMUM_THREADS": "1",
    }
    with patch.dict(os.environ, thread_controls):
        return _build_products(tmp_path_factory)


def _build_products(
    tmp_path_factory: pytest.TempPathFactory,
) -> tuple[ExperimentProduct, ExperimentProduct, EvaluationRow]:
    tmp_path = tmp_path_factory.mktemp("authenticated-interval")
    inputs = tmp_path / "inputs"
    predictions = prepare_fitted_spatial_predictions(
        payload(inputs),
        input_root=inputs,
        cache_root=tmp_path / "cache",
        destination=tmp_path / "predictions",
        workers=1,
    )
    _, _, folds, rows, methods = read_withheld_predictions(
        predictions.directory,
        expected_manifest_sha256=predictions.manifest_sha256,
    )
    generated = next(iter(rows.values()))
    generated_pollen = cast(dict[str, float], generated["pollen_fraction"])
    taxa = tuple(sorted(generated_pollen))
    bin_id = str(generated["bin_id"])
    entries: list[EffortDeclaration] = []
    effort_root = tmp_path / "effort"
    for fold_id in sorted(folds):
        for method in methods:
            record_ids = cast(list[str], folds[fold_id]["test_record_ids"])
            record_id = record_ids[0]
            evidence_path, evidence_sha256 = _store_effort(effort_root, record_id, 10)
            entries.append(
                EffortDeclaration(
                    fold_id,
                    record_id,
                    bin_id,
                    method,
                    taxa,
                    10,
                    len(entries),
                    evidence_path,
                    evidence_sha256,
                )
            )
    plan = ObservationUncertaintyPlan(
        predictions.manifest_sha256, tuple(entries), 10, 0.9
    )
    uncertainty = generate_pollen_observation_uncertainty(
        predictions.directory,
        plan,
        evidence_root=effort_root,
        destination=tmp_path / "uncertainty",
    )
    fold_id, method = next(key for key in sorted(rows) if key[1] == FITTED_METHOD)
    source = rows[(fold_id, method)]
    row = _evaluation_row(source, method)
    return predictions, uncertainty, row


def _freeze(
    products: tuple[ExperimentProduct, ExperimentProduct, EvaluationRow],
    *,
    row: EvaluationRow | None = None,
    uncertainty: ExperimentProduct | None = None,
) -> EvaluationRow:
    predictions, original_uncertainty, original_row = products
    selected = original_uncertainty if uncertainty is None else uncertainty
    return freeze_authenticated_pollen_interval(
        original_row if row is None else row,
        predictions=predictions.directory,
        expected_prediction_manifest_sha256=predictions.manifest_sha256,
        uncertainty=selected.directory,
        expected_uncertainty_manifest_sha256=selected.manifest_sha256,
    )


def test_governed_conditional_interval_is_bound_before_outcomes(
    products: tuple[ExperimentProduct, ExperimentProduct, EvaluationRow],
) -> None:
    _, uncertainty, _ = products
    frozen = _freeze(products)
    assert frozen.interval is not None
    assert frozen.interval.uncertainty_kind == "predictive_observation"
    assert frozen.interval.propagated_sources == ("observation_process",)
    assert frozen.interval.nominal_coverage == 0.9
    assert frozen.interval.profile_id.startswith(
        f"{AUTHENTICATED_CONDITIONAL_INTERVAL_PROFILE}:{uncertainty.manifest_sha256}:"
    )
    assert frozen.observation is None
    assert frozen.prediction_frozen_at is not None
    assert frozen.prediction_sha256 is not None
    assert frozen.source_model is not None
    assert frozen.source_model.kind == "fitted_spatial"
    envelope = json.loads(str(frozen.prediction_manifest_json))
    assert envelope["schema_version"] == "pollenomics-evaluation-prediction.v2"
    assert envelope["interval"]["limits"] == [
        list(item) for item in frozen.interval.limits
    ]


def test_generated_pair_uses_one_policy_profile(
    products: tuple[ExperimentProduct, ExperimentProduct, EvaluationRow],
) -> None:
    from bijux_pollenomics.analysis.lra_validation.evaluation.prediction_product.receipt import (
        validate_row,
    )
    from bijux_pollenomics.analysis.lra_validation.evaluation.prediction_product.interval_provenance import (
        ledger_rows,
        validate_interval_row,
    )
    from ..prediction_product.test_product import _protocols

    predictions, uncertainty, fitted = products
    _, _, folds, rows, _ = read_withheld_predictions(
        predictions.directory, expected_manifest_sha256=predictions.manifest_sha256
    )
    baseline = _evaluation_row(
        rows[(fitted.fold_id, TRAINING_MEAN_METHOD)], TRAINING_MEAN_METHOD
    )
    frozen = (_freeze(products, row=fitted), _freeze(products, row=baseline))
    protocol = _protocols()[0]
    scope = replace(protocol.scope, taxa=tuple(sorted(dict(fitted.prediction or ()))))
    cell = replace(
        protocol.policy.cells[2],
        interval_profile_id=f"{AUTHENTICATED_CONDITIONAL_INTERVAL_PROFILE}:{uncertainty.manifest_sha256}",
    )
    for row in frozen:
        validate_row(row, protocol_id="grouped_outer", cell=cell, scope=scope)
    witness = (uncertainty.directory / "manifest.json").read_text()
    ledger = ledger_rows(
        witness,
        policy=cell.interval_profile_id,
        expected_sha256=uncertainty.manifest_sha256,
        expected_parent_sha256=predictions.manifest_sha256,
    )
    for row in frozen:
        validate_interval_row(row, ledger, protocol_id="grouped_outer")
    assert frozen[0].interval is not None and frozen[1].interval is not None
    assert frozen[0].interval.profile_id != frozen[1].interval.profile_id
    substituted = replace(
        frozen[0],
        interval=replace(
            frozen[0].interval,
            profile_id=frozen[1].interval.profile_id,
            limits=frozen[1].interval.limits,
        ),
    )
    with pytest.raises(ValidationRefusal, match="uncertainty ledger"):
        validate_interval_row(substituted, ledger, protocol_id="grouped_outer")
    with pytest.raises(ValidationRefusal, match="manifest bytes"):
        ledger_rows(
            witness + " ",
            policy=cell.interval_profile_id,
            expected_sha256=uncertainty.manifest_sha256,
            expected_parent_sha256=predictions.manifest_sha256,
        )
    with pytest.raises(ValidationRefusal, match="not UTF-8"):
        ledger_rows(
            "\ud800",
            policy=cell.interval_profile_id,
            expected_sha256=uncertainty.manifest_sha256,
            expected_parent_sha256=predictions.manifest_sha256,
        )
    with pytest.raises(ValidationRefusal, match="uncertainty manifest fields"):
        ledger_rows(
            witness,
            policy=cell.interval_profile_id,
            expected_sha256=uncertainty.manifest_sha256,
            expected_parent_sha256="0" * 64,
        )
    from bijux_pollenomics.analysis.lra_validation.contracts import Fold
    from bijux_pollenomics.analysis.lra_validation.evaluation.contracts import (
        EvaluationScope,
        EvaluationSite,
        ExternalInput,
        Support,
    )
    from bijux_pollenomics.analysis.lra_validation.evaluation.grouped_products.rows import (
        adapt_authenticated_grouped_withheld_pollen_rows,
    )

    parents = list(rows.values())
    exemplar = {str(parent["record_id"]): parent for parent in parents}
    graph: dict[str, tuple[str, ...]] = {record: () for record in exemplar}
    external: dict[str, ExternalInput] = {}
    for parent in parents:
        source = (
            parent
            if parent["method"] == FITTED_METHOD
            else parent["baseline_model_manifest"]
        )
        lineage = (
            source["training_dependency_graph"]
            if parent["method"] == FITTED_METHOD
            else source["input_lineage"]
        )
        for key, values in lineage.items():
            normalized = tuple(sorted(values))
            assert key not in graph or graph[key] == normalized
            graph[key] = normalized
        for key in source["training_external_ids"]:
            role = (
                "training_derived_product"
                if key.startswith("experiment-fit:")
                else "fixed_parameter"
            )
            external[key] = ExternalInput(key, role, key.split(":", 1)[1], None)
    sites = []
    for record, parent in exemplar.items():
        geometry = json.loads(
            (
                predictions.directory.parent / "inputs" / f"{record}-geometry.json"
            ).read_text()
        )
        support = Support(
            geometry["latitude"],
            geometry["longitude"],
            parent["support"]["local_support_radius_m"],
            0,
            5400,
            5600,
            parent["target_geometry_sha256"],
            "EPSG:4326",
            "BP",
            "bounded-footprint-radius-v1",
            "typed-bp-interval-v1",
        )
        sites.append(
            EvaluationSite(
                record,
                record,
                parent["group_id"],
                record,
                parent["bin_id"],
                (),
                f"vegetation:{record}",
                f"pollen:{record}",
                support,
            )
        )
    typed_folds = tuple(
        Fold(
            value["fold_id"],
            tuple(value["train_record_ids"]),
            tuple(value["test_record_ids"]),
            tuple(value["train_group_ids"]),
            tuple(value["test_group_ids"]),
        )
        for value in folds.values()
    )
    real_scope = EvaluationScope(
        "synthetic-grouped",
        tuple(sites),
        typed_folds,
        tuple(graph.items()),
        tuple(sorted(dict(fitted.prediction or ()))),
        external_inputs=tuple(external.values()),
    )
    adapted = adapt_authenticated_grouped_withheld_pollen_rows(
        predictions.directory,
        expected_prediction_manifest_sha256=predictions.manifest_sha256,
        uncertainty=uncertainty.directory,
        expected_uncertainty_manifest_sha256=uncertainty.manifest_sha256,
        scope=real_scope,
    )
    assert len(adapted) == len(rows)
    for row in adapted:
        validate_row(row, protocol_id="grouped_outer", cell=cell, scope=real_scope)
        validate_interval_row(row, ledger, protocol_id="grouped_outer")


def test_v1_training_mean_replay_retains_legacy_arithmetic(
    products: tuple[ExperimentProduct, ExperimentProduct, EvaluationRow],
) -> None:
    from bijux_pollenomics.analysis.lra_validation.contracts import manifest_sha256
    from bijux_pollenomics.analysis.lra_validation.experiments.reading.training_mean import (
        validate_training_mean_prediction,
    )

    predictions, _, _ = products
    _, _, _, rows, _ = read_withheld_predictions(
        predictions.directory, expected_manifest_sha256=predictions.manifest_sha256
    )
    source = deepcopy(
        next(row for (_, method), row in rows.items() if method == TRAINING_MEAN_METHOD)
    )
    model = source["baseline_model_manifest"]
    model["schema_version"] = "lra-grouped-outer-training-mean.v1"
    compositions = model["training_compositions"]
    taxa = set(next(iter(compositions.values())))
    source["vegetation_fraction"] = {
        taxon: sum(values[taxon] for values in compositions.values())
        / len(compositions)
        for taxon in taxa
    }
    source["baseline_model_sha256"] = manifest_sha256(model)
    source["prediction_manifest_sha256"] = manifest_sha256(
        {
            key: value
            for key, value in source.items()
            if key != "prediction_manifest_sha256"
        }
    )
    validate_training_mean_prediction(source, source["outer_fold"])


def test_training_mean_interval_uses_distinct_authenticated_source(
    products: tuple[ExperimentProduct, ExperimentProduct, EvaluationRow],
) -> None:
    predictions, uncertainty, _ = products
    _, _, _, rows, _ = read_withheld_predictions(
        predictions.directory,
        expected_manifest_sha256=predictions.manifest_sha256,
    )
    _, source = next(
        (key, value)
        for key, value in sorted(rows.items())
        if key[1] == TRAINING_MEAN_METHOD
    )
    frozen = freeze_authenticated_pollen_interval(
        _evaluation_row(source, TRAINING_MEAN_METHOD),
        predictions=predictions.directory,
        expected_prediction_manifest_sha256=predictions.manifest_sha256,
        uncertainty=uncertainty.directory,
        expected_uncertainty_manifest_sha256=uncertainty.manifest_sha256,
    )
    assert frozen.source_model is not None
    assert frozen.source_model.kind == "admitted_reconstruction_training_mean"
    assert frozen.fitted_model_sha256 is None
    envelope = json.loads(str(frozen.prediction_manifest_json))
    assert envelope["schema_version"] == "pollenomics-evaluation-prediction.v2"


@pytest.mark.parametrize(
    "field", ["fitted_model_sha256", "fit_input_ids", "prediction"]
)
def test_fitted_parent_and_prediction_denominator_must_match(
    products: tuple[ExperimentProduct, ExperimentProduct, EvaluationRow], field: str
) -> None:
    row = products[2]
    changes: dict[str, Any] = {
        "fitted_model_sha256": "f" * 64,
        "fit_input_ids": (*row.fit_input_ids, "unbound"),
        "prediction": (("other", 1.0),),
    }
    with pytest.raises(ValidationRefusal):
        _freeze(products, row=replace(row, **{field: changes[field]}))


def test_rehashed_nonconditional_draw_product_refuses(
    tmp_path: Path,
    products: tuple[ExperimentProduct, ExperimentProduct, EvaluationRow],
) -> None:
    original = products[1]
    target = tmp_path / "changed-uncertainty"
    shutil.copytree(original.directory, target)
    copied = ExperimentProduct(
        target, original.manifest_sha256, original.scientific_content_sha256
    )

    def mutate(rows: list[dict[str, Any]]) -> None:
        selected = next(row for row in rows if row["status"] == "generated")
        result = selected["engine_result"]
        result["interval_kind"] = "latent_composition"
        selected["engine_result_canonical_json"] = canonical_json(result)
        from bijux_pollenomics.analysis.lra_validation.contracts import manifest_sha256

        selected["engine_result_sha256"] = manifest_sha256(result)

    changed = rewrite(copied, member="uncertainty.json", member_change=mutate)
    with pytest.raises(ValidationRefusal):
        _freeze(products, uncertainty=changed)


def test_rehashed_timing_authority_claim_refuses(
    tmp_path: Path,
    products: tuple[ExperimentProduct, ExperimentProduct, EvaluationRow],
) -> None:
    original = products[1]
    target = tmp_path / "changed-timing-posture"
    shutil.copytree(original.directory, target)
    copied = ExperimentProduct(
        target, original.manifest_sha256, original.scientific_content_sha256
    )
    changed = rewrite(
        copied,
        payload_change=lambda payload: payload.update(
            declaration_timing_authenticated=True
        ),
    )
    with pytest.raises(ValidationRefusal):
        _freeze(products, uncertainty=changed)


def test_wrong_independently_retained_product_hash_refuses(
    products: tuple[ExperimentProduct, ExperimentProduct, EvaluationRow],
) -> None:
    predictions, uncertainty, row = products
    with pytest.raises(ValidationRefusal):
        freeze_authenticated_pollen_interval(
            row,
            predictions=predictions.directory,
            expected_prediction_manifest_sha256=predictions.manifest_sha256,
            uncertainty=uncertainty.directory,
            expected_uncertainty_manifest_sha256="0" * 64,
        )


def _complete_rows(predictions: ExperimentProduct) -> tuple[EvaluationRow, ...]:
    _, _, _, retained, _ = read_withheld_predictions(
        predictions.directory,
        expected_manifest_sha256=predictions.manifest_sha256,
    )
    return tuple(
        _evaluation_row(source, method)
        for (_, method), source in sorted(retained.items())
    )


def test_batch_freezes_complete_paired_denominator_once(
    products: tuple[ExperimentProduct, ExperimentProduct, EvaluationRow],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    predictions, uncertainty, _ = products
    rows = _complete_rows(predictions)
    original = intervals._authenticated_draws
    authenticate = Mock(wraps=original)
    monkeypatch.setattr(intervals, "_authenticated_draws", authenticate)
    frozen = freeze_authenticated_pollen_rows(
        rows,
        predictions=predictions.directory,
        expected_prediction_manifest_sha256=predictions.manifest_sha256,
        uncertainty=uncertainty.directory,
        expected_uncertainty_manifest_sha256=uncertainty.manifest_sha256,
    )
    assert authenticate.call_count == 1
    assert len(frozen) == len(rows)
    assert all(
        row.interval is not None and row.source_model is not None for row in frozen
    )
    assert {
        row.source_model.kind for row in frozen if row.source_model is not None
    } == {
        "fitted_spatial",
        "admitted_reconstruction_training_mean",
    }


def test_batch_refuses_incomplete_or_parent_mismatched_ledger(
    products: tuple[ExperimentProduct, ExperimentProduct, EvaluationRow],
) -> None:
    predictions, uncertainty, _ = products
    rows = _complete_rows(predictions)
    common: _FreezeInputs = {
        "predictions": predictions.directory,
        "expected_prediction_manifest_sha256": predictions.manifest_sha256,
        "uncertainty": uncertainty.directory,
        "expected_uncertainty_manifest_sha256": uncertainty.manifest_sha256,
    }
    with pytest.raises(ValidationRefusal, match="uncertainty denominator"):
        freeze_authenticated_pollen_rows(rows[:-1], **common)
    failed = replace(
        rows[0],
        status="prediction_failed",
        prediction=None,
        fitted_model_sha256=None,
        fit_input_ids=(),
        reason="parent_refused:synthetic",
    )
    with pytest.raises(ValidationRefusal, match="differs from its parent terminal"):
        freeze_authenticated_pollen_rows((failed, *rows[1:]), **common)


@pytest.mark.parametrize(
    ("source_status", "parent_status"),
    [
        ("prediction_refused", "refused"),
        ("prediction_refused", "not_run"),
        ("not_run", "refused"),
        ("not_run", "not_run"),
    ],
)
def test_batch_preserves_authenticated_parent_failure_without_values(
    products: tuple[ExperimentProduct, ExperimentProduct, EvaluationRow],
    monkeypatch: pytest.MonkeyPatch,
    source_status: str,
    parent_status: str,
) -> None:
    from bijux_pollenomics.analysis.lra_validation.evaluation.prediction_product.interval_provenance import (
        validate_interval_row,
    )

    predictions, uncertainty, _ = products
    rows = _complete_rows(predictions)
    plan, parents, retained, statuses = intervals._authenticated_draws(
        predictions.directory,
        expected_prediction_manifest_sha256=predictions.manifest_sha256,
        uncertainty=uncertainty.directory,
        expected_uncertainty_manifest_sha256=uncertainty.manifest_sha256,
    )
    key = rows[0].fold_id, rows[0].model_id
    parents = dict(parents)
    parents.pop(key)
    source = {
        "status": source_status,
        "reason_code": "parent_prediction_not_generated"
        if source_status == "prediction_refused"
        else "observation_generation_interrupted",
        "prediction_sha256": None,
        "engine_result": None,
        "engine_result_sha256": None,
        "engine_result_canonical_json": None,
    }
    retained = {**retained, key: source}
    statuses = {**statuses, key: (parent_status, "synthetic_refusal")}
    monkeypatch.setattr(
        intervals,
        "_authenticated_draws",
        lambda *args, **kwargs: (plan, parents, retained, statuses),
    )
    failure = replace(
        rows[0],
        status="prediction_failed",
        prediction=None,
        fitted_model_sha256=None,
        fit_input_ids=(),
        reason="parent_refused:wrong_refusal",
    )
    with pytest.raises(ValidationRefusal, match="differs from its parent terminal"):
        freeze_authenticated_pollen_rows(
            (failure, *rows[1:]),
            predictions=predictions.directory,
            expected_prediction_manifest_sha256=predictions.manifest_sha256,
            uncertainty=uncertainty.directory,
            expected_uncertainty_manifest_sha256=uncertainty.manifest_sha256,
        )
    failure = replace(failure, reason=f"parent_{parent_status}:synthetic_refusal")
    frozen = freeze_authenticated_pollen_rows(
        (failure, *rows[1:]),
        predictions=predictions.directory,
        expected_prediction_manifest_sha256=predictions.manifest_sha256,
        uncertainty=uncertainty.directory,
        expected_uncertainty_manifest_sha256=uncertainty.manifest_sha256,
    )
    assert frozen[0] == failure
    assert frozen[0].prediction is None
    assert frozen[0].source_model is None
    assert all(row.interval is not None for row in frozen[1:])
    validate_interval_row(
        frozen[0],
        {(frozen[0].fold_id, frozen[0].record_id, frozen[0].model_id): source},
        protocol_id="grouped_outer",
    )


def test_rehashed_wrong_equal_tail_interval_refuses(
    tmp_path: Path,
    products: tuple[ExperimentProduct, ExperimentProduct, EvaluationRow],
) -> None:
    from bijux_pollenomics.analysis.lra_validation.contracts import manifest_sha256

    original = products[1]
    target = tmp_path / "changed-uncertainty"
    shutil.copytree(original.directory, target)
    copied = ExperimentProduct(
        target, original.manifest_sha256, original.scientific_content_sha256
    )

    def mutate(rows: list[dict[str, Any]]) -> None:
        selected = next(row for row in rows if row["status"] == "generated")
        result = selected["engine_result"]
        effort = result["declaration"]["effort"]
        taxon = result["declaration"]["taxa"][0]
        result["marginal_predictive_intervals"][taxon].update(
            lower_count=0, upper_count=effort, lower_fraction=0.0, upper_fraction=1.0
        )
        selected["engine_result_canonical_json"] = canonical_json(result)
        selected["engine_result_sha256"] = manifest_sha256(result)

    changed = rewrite(copied, member="uncertainty.json", member_change=mutate)
    with pytest.raises(ValidationRefusal, match="equal-tail"):
        _freeze(products, uncertainty=changed)
