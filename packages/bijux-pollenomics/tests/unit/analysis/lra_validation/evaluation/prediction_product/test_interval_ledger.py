"""Check ledger-bound paired prediction products and replay custody."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.analysis.lra_validation.contracts import (
    ValidationRefusal,
    canonical_json,
    manifest_sha256,
)
from bijux_pollenomics.analysis.lra_validation.evaluation.contracts import (
    freeze_evaluation_prediction,
)
from bijux_pollenomics.analysis.lra_validation.evaluation.interval_profiles import (
    AUTHENTICATED_BLOCK_CONDITIONAL_INTERVAL_PROFILE,
    AUTHENTICATED_CONDITIONAL_INTERVAL_PROFILE,
    interval_profile_matches,
)
from bijux_pollenomics.analysis.lra_validation.evaluation.policy import (
    validate_evaluation_policy,
)
from bijux_pollenomics.analysis.lra_validation.evaluation.prediction_product import (
    product as owner,
)
from bijux_pollenomics.analysis.lra_validation.evaluation.prediction_product.interval_provenance import (
    validate_interval_row,
)
from bijux_pollenomics.analysis.lra_validation.evaluation.prediction_product.parent_provenance import (
    parent_rows,
    validate_parent_row,
)
from bijux_pollenomics.analysis.lra_validation.evaluation.release import (
    admit_final_evaluation_release,
)
from bijux_pollenomics.analysis.lra_validation.experiments.configuration import (
    BLOCK_PROFILE,
    FITTED_METHOD,
    FITTED_PROFILE,
)
from bijux_pollenomics.analysis.lra_validation.experiments.outputs import publish_phase

from . import test_product as fixture


def test_profile_matching_preserves_legacy_and_requires_exact_digest_components() -> (
    None
):
    common = f"{AUTHENTICATED_CONDITIONAL_INTERVAL_PROFILE}:{'a' * 64}"
    assert interval_profile_matches("legacy-profile", "legacy-profile")
    assert interval_profile_matches(f"{common}:{'b' * 64}", common)
    assert not interval_profile_matches(common, common)
    assert not interval_profile_matches(f"{common}:bad", common)
    assert not interval_profile_matches(f"{common}:{'B' * 64}", common)
    assert not interval_profile_matches(f"{common}:{'b' * 64}:extra", common)
    assert not interval_profile_matches(None, common)


@pytest.mark.parametrize(
    ("protocol", "status", "reason"),
    [
        ("grouped_outer", "prediction_refused", "parent_refused:fixture"),
        ("grouped_outer", "prediction_refused", "parent_not_run:fixture"),
        ("grouped_outer", "not_run", "parent_not_run:fixture"),
        ("grouped_outer", "not_run", "parent_refused:fixture"),
        ("spatial_block", "parent_refused", "parent_refused:fixture"),
        ("spatial_block", "parent_not_run", "parent_not_run:fixture"),
    ],
)
def test_replay_binds_failed_prediction_to_supported_parent_status(
    protocol: str, status: str, reason: str
) -> None:
    row = fixture._row(
        "fold",
        "record",
        FITTED_METHOD,
        experiment="all_target_pollen_withheld",
        target="pollen_composition",
    )
    failed = replace(row, status="prediction_failed", reason=reason)
    key = (row.fold_id, row.record_id, row.model_id)
    entry = {
        "status": status,
        "parent_status": "refused" if "refused" in status else "not_run",
        "prediction_sha256": None,
        "reason_code": {
            "prediction_refused": "parent_prediction_not_generated",
            "not_run": "observation_generation_interrupted",
            "parent_refused": "parent_prediction_refused",
            "parent_not_run": "parent_prediction_not_run",
        }[status],
        "engine_result": None,
        "engine_result_sha256": None,
        "engine_result_canonical_json": None,
    }
    validate_interval_row(failed, {key: entry}, protocol_id=protocol)
    with pytest.raises(ValidationRefusal, match="ledger status"):
        validate_interval_row(
            failed, {key: {"status": "sampler_refused"}}, protocol_id=protocol
        )
    with pytest.raises(ValidationRefusal, match="ledger status"):
        validate_interval_row(
            replace(failed, reason="parent_refused:"),
            {key: entry},
            protocol_id=protocol,
        )
    with pytest.raises(ValidationRefusal, match="ledger status"):
        validate_interval_row(
            failed,
            {key: {**entry, "prediction_sha256": "a" * 64}},
            protocol_id=protocol,
        )
    with pytest.raises(ValidationRefusal, match="ledger status"):
        validate_interval_row(
            failed, {key: {**entry, "engine_result": {}}}, protocol_id=protocol
        )
    with pytest.raises(ValidationRefusal, match="ledger status"):
        validate_interval_row(
            failed, {key: {**entry, "reason_code": "other"}}, protocol_id=protocol
        )
    with pytest.raises(ValidationRefusal, match="ledger status"):
        validate_interval_row(
            failed, {key: {**entry, "status": []}}, protocol_id=protocol
        )
    without_parent = {
        field: value for field, value in entry.items() if field != "prediction_sha256"
    }
    with pytest.raises(ValidationRefusal, match="ledger status"):
        validate_interval_row(failed, {key: without_parent}, protocol_id=protocol)
    if protocol == "spatial_block":
        opposite = (
            "parent_not_run:fixture"
            if status == "parent_refused"
            else "parent_refused:fixture"
        )
        with pytest.raises(ValidationRefusal, match="ledger status"):
            validate_interval_row(
                replace(failed, reason=opposite), {key: entry}, protocol_id=protocol
            )


@pytest.mark.parametrize("protocol", ["grouped_outer", "spatial_block"])
@pytest.mark.parametrize("status", ["refused", "not_run"])
def test_parent_witness_binds_exact_failure_reason(
    tmp_path: Path, protocol: str, status: str
) -> None:
    row = fixture._row(
        "fold",
        "record",
        FITTED_METHOD,
        experiment="all_target_pollen_withheld",
        target="pollen_composition",
    )
    failure = {
        "fold_id": row.fold_id,
        "method": row.model_id,
        "status": status,
        "reason_code": "actual_reason",
    }
    failure["record_ids" if protocol == "grouped_outer" else "record_id"] = (
        [row.record_id] if protocol == "grouped_outer" else row.record_id
    )
    stage = tmp_path / "stage"
    stage.mkdir()
    parent = publish_phase(
        stage,
        tmp_path / "parent",
        phase="predictions",
        profile=FITTED_PROFILE if protocol == "grouped_outer" else BLOCK_PROFILE,
        scientific={"predictions": [], "failures": [failure]},
    )
    witness = (parent.directory / "manifest.json").read_text()
    retained = parent_rows(
        witness, expected_sha256=parent.manifest_sha256, protocol_id=protocol
    )
    key = (row.fold_id, row.record_id, row.model_id)
    failed = replace(
        row, status="prediction_failed", reason=f"parent_{status}:actual_reason"
    )
    validate_parent_row(failed, retained, {key: {}})
    with pytest.raises(ValidationRefusal, match="reason differs"):
        validate_parent_row(
            replace(failed, reason=f"parent_{status}:invented"), retained, {key: {}}
        )
    with pytest.raises(ValidationRefusal, match="manifest bytes"):
        parent_rows(
            witness + " ", expected_sha256=parent.manifest_sha256, protocol_id=protocol
        )


def _candidate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, grouped_failure: bool = False
) -> owner.SixCellPredictionProduct:
    initial = fixture._protocols()
    protocols = []
    locators = []
    generated: dict[str, dict[tuple[str, str], tuple[Any, ...]]] = {}
    for protocol, prefix in zip(
        initial,
        (
            AUTHENTICATED_CONDITIONAL_INTERVAL_PROFILE,
            AUTHENTICATED_BLOCK_CONDITIONAL_INTERVAL_PROFILE,
        ),
        strict=True,
    ):
        combinations = owner._CELLS
        adapted = {key: fixture._rows(protocol, *key) for key in combinations}
        if grouped_failure and protocol.protocol_id == "grouped_outer":
            first, *remaining = adapted[combinations[2]]
            failed = replace(
                first,
                status="prediction_failed",
                prediction=None,
                reason="parent_refused:actual_reason",
                prediction_sha256=None,
                prediction_manifest_json=None,
                prediction_frozen_at=None,
                fitted_model_sha256=None,
                fit_input_ids=(),
                interval=None,
                source_model=None,
            )
            adapted[combinations[2]] = (failed, *remaining)
        results = []
        parent_predictions = []
        parent_failures = []
        result_ids = {}
        for row in adapted[combinations[2]]:
            if row.status == "prediction_failed":
                parent_failures.append(
                    {
                        "fold_id": row.fold_id,
                        "record_ids": [row.record_id],
                        "method": row.model_id,
                        "status": "refused",
                        "reason_code": "actual_reason",
                    }
                )
                results.append(
                    {
                        "entry": {
                            "fold_id": row.fold_id,
                            "record_id": row.record_id,
                            "method": row.model_id,
                        },
                        "status": "not_run",
                        "reason_code": "observation_generation_interrupted",
                        "prediction_sha256": None,
                        "engine_result": None,
                        "engine_result_sha256": None,
                        "engine_result_canonical_json": None,
                    }
                )
                continue
            assert row.interval is not None
            assert row.source_model is not None
            parent = {
                "fold_id": row.fold_id,
                "record_id": row.record_id,
                "method": row.model_id,
                "pollen_fraction": dict(row.prediction or ()),
                (
                    "model_sha256"
                    if row.model_id == FITTED_METHOD
                    else "baseline_model_sha256"
                ): row.source_model.sha256,
            }
            prediction_id = manifest_sha256(parent)
            parent_predictions.append(
                {**parent, "prediction_manifest_sha256": prediction_id}
            )
            result = {
                "unit": [row.fold_id, row.record_id, row.model_id],
                "declaration": {
                    "prediction_sha256": prediction_id,
                    "input_pollen_fraction": dict(row.prediction or ()),
                    "coverage": row.interval.nominal_coverage,
                    "taxa": [taxon for taxon, _, _ in row.interval.limits],
                },
                "marginal_predictive_intervals": {
                    taxon: {"lower_fraction": lower, "upper_fraction": upper}
                    for taxon, lower, upper in row.interval.limits
                },
            }
            result_id = manifest_sha256(result)
            key = (row.fold_id, row.record_id, row.model_id)
            result_ids[key] = result_id
            results.append(
                {
                    "entry": {
                        "fold_id": row.fold_id,
                        "record_id": row.record_id,
                        "method": row.model_id,
                    },
                    "status": "generated",
                    "prediction_sha256": prediction_id,
                    "engine_result": result,
                    "engine_result_sha256": result_id,
                    "engine_result_canonical_json": canonical_json(result),
                }
            )
        profile = (
            FITTED_PROFILE if protocol.protocol_id == "grouped_outer" else BLOCK_PROFILE
        )
        parent_stage = tmp_path / f"{protocol.protocol_id}-parent-stage"
        parent_stage.mkdir()
        parent_product = publish_phase(
            parent_stage,
            tmp_path / f"{protocol.protocol_id}-parent",
            phase="predictions",
            profile=profile,
            scientific={"predictions": parent_predictions, "failures": parent_failures},
        )
        stage = tmp_path / f"{protocol.protocol_id}-stage"
        stage.mkdir()
        ledger = publish_phase(
            stage,
            tmp_path / protocol.protocol_id,
            phase="observation_uncertainty",
            profile=profile,
            scientific={
                "schema_version": "lra-observation-uncertainty.v1"
                if protocol.protocol_id == "grouped_outer"
                else "lra-spatial-block-observation-uncertainty.v1",
                "prediction_manifest_sha256": parent_product.manifest_sha256,
                "uncertainty_scope": "conditional_observation_process_only",
                "rows": results,
            },
        )
        common = f"{prefix}:{ledger.manifest_sha256}"
        payload = json.loads(protocol.policy.canonical_policy_json)
        for cell in payload["cells"]:
            if cell["target"] == "pollen_composition":
                cell["interval_profile_id"] = common
        policy = validate_evaluation_policy(
            payload,
            scope=protocol.scope,
            first_test_access_at=protocol.policy.first_test_access_at,
        )
        protocols.append(replace(protocol, policy=policy))
        updated = []
        for row in adapted[combinations[2]]:
            if row.status == "prediction_failed":
                updated.append(row)
                continue
            assert row.interval is not None
            interval = replace(
                row.interval,
                profile_id=f"{common}:{result_ids[(row.fold_id, row.record_id, row.model_id)]}",
            )
            updated.append(
                freeze_evaluation_prediction(
                    replace(
                        row,
                        interval=interval,
                        prediction_sha256=None,
                        prediction_manifest_json=None,
                        prediction_frozen_at=None,
                    )
                )
            )
        adapted[combinations[2]] = tuple(updated)
        generated[protocol.protocol_id] = adapted
        other = owner.RetainedProductLocator(tmp_path / "unused", "1" * 64)
        locators.append(
            owner.ProtocolProductLocators(
                other,
                owner.RetainedProductLocator(
                    parent_product.directory, parent_product.manifest_sha256
                ),
                owner.RetainedProductLocator(ledger.directory, ledger.manifest_sha256),
            )
        )
    monkeypatch.setattr(
        owner, "_adapter_rows", lambda protocol_id, *_: generated[protocol_id]
    )
    selected = tuple(protocols)
    return owner.build_six_cell_prediction_product(
        admit_final_evaluation_release(selected),
        protocols=selected,
        locators=owner.SixCellProductLocators(*locators),
    )


@pytest.mark.parametrize("mutation", ["result", "bounds", "manifest"])
def test_product_replays_both_ledger_bound_protocols_and_refuses_substitution(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mutation: str
) -> None:
    product = _candidate(tmp_path, monkeypatch)
    payload = json.loads(product.canonical_product_json)
    assert payload["schema_version"] == "pollenomics-six-cell-prediction-product.v2"
    assert len(payload["protocols"]) == 2
    pollen = [r for r in product.outcome_free_rows if r.target == "pollen_composition"]
    assert len({r.interval.profile_id for r in pollen if r.interval}) > 1
    # Simulate a self-rehashed row and receipt: another unit's result ID is not its witness.
    selected_index = next(
        i
        for i, row in enumerate(product.outcome_free_rows)
        if row.target == "pollen_composition"
    )
    row = product.outcome_free_rows[selected_index]
    other = next(
        r
        for r in pollen
        if r.fold_id == row.fold_id
        and r.record_id == row.record_id
        and r.model_id != row.model_id
    )
    assert row.interval is not None and other.interval is not None
    if mutation == "manifest":
        payload["protocols"][0]["conditional_uncertainty_manifest_json"] += " "
        with pytest.raises(ValidationRefusal, match="manifest bytes"):
            owner.SixCellPredictionProduct(
                canonical_json(payload),
                manifest_sha256(payload),
                product.release_admission_sha256,
                product.scope_sha256,
                product.protocols,
                product.outcome_free_rows,
                _factory_token=owner._FACTORY_TOKEN,
            )
        return
    interval = (
        replace(row.interval, profile_id=other.interval.profile_id)
        if mutation == "result"
        else replace(row.interval, limits=(("a", 0.0, 1.0), ("b", 0.0, 1.0)))
    )
    changed = freeze_evaluation_prediction(
        replace(
            row,
            interval=interval,
            prediction_sha256=None,
            prediction_manifest_json=None,
            prediction_frozen_at=None,
        )
    )
    rows = list(product.outcome_free_rows)
    rows[selected_index] = changed
    payload["rows"][selected_index]["prediction_sha256"] = changed.prediction_sha256
    payload["rows"][selected_index]["prediction_manifest_json"] = (
        changed.prediction_manifest_json
    )
    with pytest.raises(ValidationRefusal, match="uncertainty ledger"):
        owner.SixCellPredictionProduct(
            canonical_json(payload),
            manifest_sha256(payload),
            product.release_admission_sha256,
            product.scope_sha256,
            product.protocols,
            tuple(rows),
            _factory_token=owner._FACTORY_TOKEN,
        )


def test_product_replay_rejects_rehashed_invented_parent_reason(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    product = _candidate(tmp_path, monkeypatch, grouped_failure=True)
    payload = json.loads(product.canonical_product_json)
    index = next(
        i
        for i, entry in enumerate(payload["rows"])
        if entry["protocol_id"] == "grouped_outer"
        and entry["target"] == "pollen_composition"
        and entry["status"] == "prediction_failed"
    )
    rows = list(product.outcome_free_rows)
    rows[index] = replace(rows[index], reason="parent_refused:invented_reason")
    payload["rows"][index]["reason"] = rows[index].reason
    with pytest.raises(ValidationRefusal, match="reason differs"):
        owner.SixCellPredictionProduct(
            canonical_json(payload),
            manifest_sha256(payload),
            product.release_admission_sha256,
            product.scope_sha256,
            product.protocols,
            tuple(rows),
            _factory_token=owner._FACTORY_TOKEN,
        )
