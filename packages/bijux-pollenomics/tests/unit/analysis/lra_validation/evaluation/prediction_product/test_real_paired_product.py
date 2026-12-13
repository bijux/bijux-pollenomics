"""Use real withheld adapters with explicit local-cell failure fixtures."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.analysis.lra_validation.channels import (
    ObservationChannels,
    PollenChannel,
)
from bijux_pollenomics.analysis.lra_validation.contracts import (
    SiteRecord,
    ValidationRefusal,
    canonical_json,
    manifest_sha256,
)
from bijux_pollenomics.analysis.lra_validation.evaluation.cohort import (
    admit_reviewed_evaluation_cohort,
    freeze_evaluation_scope,
)
from bijux_pollenomics.analysis.lra_validation.evaluation.contracts import (
    EvaluationRow,
    EvaluationSite,
    ExternalInput,
    Support,
    freeze_evaluation_prediction,
)
from bijux_pollenomics.analysis.lra_validation.evaluation.interval_profiles import (
    AUTHENTICATED_CONDITIONAL_INTERVAL_PROFILE,
    AUTHENTICATED_BLOCK_CONDITIONAL_INTERVAL_PROFILE,
)
from bijux_pollenomics.analysis.lra_validation.evaluation.policy import (
    validate_evaluation_policy,
)
from bijux_pollenomics.analysis.lra_validation.evaluation.prediction_product import (
    product as owner,
)
from bijux_pollenomics.analysis.lra_validation.evaluation.release import (
    FinalEvaluationProtocol,
    admit_final_evaluation_release,
)
from bijux_pollenomics.analysis.lra_validation.experiments import (
    prepare_fitted_spatial_predictions,
    prepare_spatial_block_predictions,
    read_withheld_predictions,
    read_spatial_block_predictions,
)
from bijux_pollenomics.analysis.lra_validation.experiments.configuration import (
    FITTED_METHOD,
    FITTED_PROFILE,
    LOCAL_METHOD,
    TRAINING_MEAN_METHOD,
)
from bijux_pollenomics.analysis.lra_validation.observation_uncertainty import (
    EffortDeclaration,
    ObservationUncertaintyPlan,
    generate_pollen_observation_uncertainty,
)
from bijux_pollenomics.analysis.lra_validation.observation_uncertainty.block_contracts import (
    BlockEffortDeclaration,
    BlockObservationUncertaintyPlan,
)
from bijux_pollenomics.analysis.lra_validation.observation_uncertainty.block_workflow import (
    generate_block_pollen_observation_uncertainty,
)
from ...experiments.fitted.test_admission import block_payload
from ..intervals.test_standard import _store_effort
from ..support import policy_payload


def test_real_paired_adapters_share_one_product(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for key in (
        "OMP_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
        "MKL_NUM_THREADS",
        "NUMEXPR_NUM_THREADS",
        "VECLIB_MAXIMUM_THREADS",
    ):
        monkeypatch.setenv(key, "1")
    inputs = tmp_path / "inputs"
    block_request = block_payload(inputs)
    grouped_request = deepcopy(block_request)
    grouped_request["profile"] = FITTED_PROFILE
    grouped_request.pop("split")
    for site in grouped_request["sites"]:
        site.pop("block_id")
        site.pop("support")
    grouped = prepare_fitted_spatial_predictions(
        grouped_request,
        input_root=inputs,
        cache_root=tmp_path / "grouped-cache",
        destination=tmp_path / "grouped",
        workers=1,
    )
    block = prepare_spatial_block_predictions(
        block_request,
        input_root=inputs,
        cache_root=tmp_path / "block-cache",
        destination=tmp_path / "block",
        workers=1,
    )
    _, _, grouped_folds, grouped_rows, grouped_methods = read_withheld_predictions(
        grouped.directory, expected_manifest_sha256=grouped.manifest_sha256
    )
    _, _, block_folds, block_rows, block_methods = read_spatial_block_predictions(
        block.directory, expected_manifest_sha256=block.manifest_sha256
    )

    effort = tmp_path / "effort"
    group_entries = []
    for fold_id, fold in sorted(grouped_folds.items()):
        record = fold["test_record_ids"][0]
        path, sha = _store_effort(effort, record, 10)
        for method in grouped_methods:
            group_entries.append(
                EffortDeclaration(
                    fold_id,
                    record,
                    "test-bin",
                    method,
                    ("Alnus", "Betula"),
                    10,
                    len(group_entries),
                    path,
                    sha,
                )
            )
    grouped_uncertainty = generate_pollen_observation_uncertainty(
        grouped.directory,
        ObservationUncertaintyPlan(
            grouped.manifest_sha256, tuple(group_entries), 10, 0.9
        ),
        evidence_root=effort,
        destination=tmp_path / "grouped-uncertainty",
    )
    block_entries = []
    for fold_id, fold in sorted(block_folds.items()):
        for record in fold["test_record_ids"]:
            path, sha = _store_effort(effort, record, 10)
            for method in block_methods:
                block_entries.append(
                    BlockEffortDeclaration(
                        fold_id,
                        record,
                        "test-bin",
                        method,
                        ("Alnus", "Betula"),
                        10,
                        len(block_entries),
                        path,
                        sha,
                    )
                )
    block_uncertainty = generate_block_pollen_observation_uncertainty(
        block.directory,
        BlockObservationUncertaintyPlan(
            block.manifest_sha256, tuple(block_entries), 10, 0.9
        ),
        evidence_root=effort,
        destination=tmp_path / "block-uncertainty",
    )

    parents = list(grouped_rows.values()) + list(block_rows.values())
    exemplar = {str(parent["record_id"]): parent for parent in parents}
    assert len(exemplar) == len(block_request["sites"])
    graph: dict[str, tuple[str, ...]] = {record: () for record in exemplar}
    externals: dict[str, ExternalInput] = {}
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
            externals[key] = ExternalInput(key, role, key.split(":", 1)[1], None)
    records, sites, channels = [], [], []
    for item in block_request["sites"]:
        record = item["record_id"]
        parent = exemplar[record]
        group = parent["group_id"]
        geometry = json.loads((inputs / item["geometry"]["path"]).read_text())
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
        records.append(
            SiteRecord(
                record, item["site_id"], tuple(item["identity_keys"]), item["block_id"]
            )
        )
        sites.append(
            EvaluationSite(
                record,
                item["site_id"],
                group,
                item["block_id"],
                "test-bin",
                (),
                f"vegetation:{record}",
                f"pollen:{record}",
                support,
            )
        )
        channels.append(
            ObservationChannels(
                record,
                group,
                (PollenChannel(f"raw:{record}", "d" * 64),),
                (f"vegetation:{record}",),
            )
        )
    decisions = {
        "schema_version": "pollenomics-reviewed-evaluation-cohort-decisions.v1",
        "admission_id": "review:synthetic",
        "reviewer_id": "reviewer:fixture",
        "reviewer_authority": "declared_not_authenticated",
        "decision_date": "2026-09-24",
        "rationale": "Synthetic fixture decisions.",
        "candidate_source_manifest_sha256": "b" * 64,
        "outcome_access_status": "not_started",
        "decisions": [
            {
                "record_id": r.record_id,
                "decision": "admitted",
                "reason_codes": ["reviewed_identity_and_support"],
                "evidence_reference_ids": [f"evidence:{r.record_id}"],
            }
            for r in records
        ],
    }
    cohort = admit_reviewed_evaluation_cohort(
        canonical_json(decisions),
        manifest_sha256(decisions),
        records=tuple(records),
        sites=tuple(sites),
        observation_channels=tuple(channels),
        dependency_graph=tuple(graph.items()),
        taxa=("Alnus", "Betula"),
        external_inputs=tuple(externals.values()),
    )
    grouped_scope = freeze_evaluation_scope(
        cohort, scope_id="synthetic-paired", by_block=False
    )
    block_scope = freeze_evaluation_scope(
        cohort, scope_id="synthetic-paired", by_block=True
    )
    protocols = []
    for frozen, identifier, profile, uncertainty in (
        (
            grouped_scope,
            "grouped_outer",
            AUTHENTICATED_CONDITIONAL_INTERVAL_PROFILE,
            grouped_uncertainty,
        ),
        (
            block_scope,
            "spatial_block",
            AUTHENTICATED_BLOCK_CONDITIONAL_INTERVAL_PROFILE,
            block_uncertainty,
        ),
    ):
        payload = policy_payload(frozen.scope)
        base = {
            k: v
            for k, v in payload["cells"][0].items()
            if k not in {"cell_id", "experiment", "target", "model_id", "baseline_id"}
        }
        base["nominal_predictive_coverage"] = 0.9
        payload["cells"] = [
            dict(
                base,
                cell_id="local-vegetation",
                experiment="local_pollen_available",
                target="vegetation_cover",
                model_id=LOCAL_METHOD,
                baseline_id=TRAINING_MEAN_METHOD,
            ),
            dict(
                base,
                cell_id="withheld-vegetation",
                experiment="all_target_pollen_withheld",
                target="vegetation_cover",
                model_id=FITTED_METHOD,
                baseline_id=TRAINING_MEAN_METHOD,
            ),
            dict(
                base,
                cell_id="withheld-pollen",
                experiment="all_target_pollen_withheld",
                target="pollen_composition",
                model_id=FITTED_METHOD,
                baseline_id=TRAINING_MEAN_METHOD,
                interval_profile_id=f"{profile}:{uncertainty.manifest_sha256}",
            ),
        ]
        policy = validate_evaluation_policy(
            payload, scope=frozen.scope, first_test_access_at=fixture_access()
        )
        protocols.append(
            FinalEvaluationProtocol(
                identifier,
                frozen.scope,
                frozen.cohort_admission,
                policy,
                frozen.canonical_split_manifest_json,
                frozen.split_manifest_sha256,
            )
        )

    def local_failure(
        *args: object, scope: Any, **kwargs: object
    ) -> tuple[EvaluationRow, ...]:
        return tuple(
            EvaluationRow(
                fold_id=fold.fold_id,
                record_id=record,
                model_id=method,
                target="vegetation_cover",
                experiment="local_pollen_available",
                status="prediction_failed",
                prediction=None,
                observation=None,
                observation_reference_id=None,
                observation_kind=None,
                observation_support=None,
                prediction_sha256=None,
                prediction_manifest_json=None,
                fitted_model_sha256=None,
                prediction_frozen_at=None,
                fit_input_ids=(),
                reason="fixture_local_not_run",
            )
            for fold in scope.folds
            for record in fold.test_record_ids
            for method in (LOCAL_METHOD, TRAINING_MEAN_METHOD)
        )

    monkeypatch.setattr(
        owner, "adapt_authenticated_grouped_local_vegetation_rows", local_failure
    )
    monkeypatch.setattr(
        owner, "adapt_authenticated_spatial_block_local_vegetation_rows", local_failure
    )
    dummy = owner.RetainedProductLocator(tmp_path / "unused-local", "1" * 64)

    def selected(predictions: Any, uncertainty: Any) -> owner.ProtocolProductLocators:
        return owner.ProtocolProductLocators(
            dummy,
            owner.RetainedProductLocator(
                predictions.directory, predictions.manifest_sha256
            ),
            owner.RetainedProductLocator(
                uncertainty.directory, uncertainty.manifest_sha256
            ),
        )

    typed = tuple(protocols)
    product = owner.build_six_cell_prediction_product(
        admit_final_evaluation_release(typed),
        protocols=typed,
        locators=owner.SixCellProductLocators(
            selected(grouped, grouped_uncertainty), selected(block, block_uncertainty)
        ),
    )
    payload = json.loads(product.canonical_product_json)
    assert payload["schema_version"] == "pollenomics-six-cell-prediction-product.v2"
    for protocol in ("grouped_outer", "spatial_block"):
        pollen = [
            row
            for row in product.rows_for(protocol)
            if row.target == "pollen_composition" and row.status == "predicted"
        ]
        assert {row.model_id for row in pollen} == {FITTED_METHOD, TRAINING_MEAN_METHOD}
        assert len({row.interval.profile_id for row in pollen if row.interval}) > 1
        index = next(
            i
            for i, receipt in enumerate(payload["rows"])
            if receipt["protocol_id"] == protocol
            and receipt["target"] == "pollen_composition"
            and receipt["status"] == "predicted"
        )
        row = product.outcome_free_rows[index]
        paired = next(
            other
            for other in pollen
            if other.fold_id == row.fold_id
            and other.record_id == row.record_id
            and other.model_id != row.model_id
        )
        assert row.interval is not None and paired.interval is not None
        for interval in (
            replace(row.interval, profile_id=paired.interval.profile_id),
            replace(row.interval, limits=(("Alnus", 0.0, 1.0), ("Betula", 0.0, 1.0))),
        ):
            changed = freeze_evaluation_prediction(
                replace(
                    row,
                    interval=interval,
                    prediction_sha256=None,
                    prediction_manifest_json=None,
                    prediction_frozen_at=None,
                )
            )
            forged = deepcopy(payload)
            forged["rows"][index]["prediction_sha256"] = changed.prediction_sha256
            forged["rows"][index]["prediction_manifest_json"] = (
                changed.prediction_manifest_json
            )
            changed_rows = list(product.outcome_free_rows)
            changed_rows[index] = changed
            with pytest.raises(ValidationRefusal, match="uncertainty ledger"):
                owner.SixCellPredictionProduct(
                    canonical_json(forged),
                    manifest_sha256(forged),
                    product.release_admission_sha256,
                    product.scope_sha256,
                    product.protocols,
                    tuple(changed_rows),
                    _factory_token=owner._FACTORY_TOKEN,
                )


def fixture_access():
    from ..support import ACCESS

    return ACCESS
