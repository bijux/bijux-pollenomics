"""Exercise a generated spatial-block interval pair against one policy."""

from __future__ import annotations

from dataclasses import replace
import json
from pathlib import Path
from typing import cast

import pytest

from bijux_pollenomics.analysis.lra_validation.contracts import Fold
from bijux_pollenomics.analysis.lra_validation.evaluation.block_products.rows import (
    adapt_authenticated_spatial_block_withheld_pollen_rows,
)
from bijux_pollenomics.analysis.lra_validation.evaluation.contracts import (
    EvaluationScope,
    EvaluationSite,
    ExternalInput,
    Support,
)
from bijux_pollenomics.analysis.lra_validation.evaluation.intervals.spatial_blocks import (
    AUTHENTICATED_BLOCK_CONDITIONAL_INTERVAL_PROFILE,
    freeze_authenticated_block_pollen_interval,
)
from bijux_pollenomics.analysis.lra_validation.evaluation.prediction_product.receipt import (
    validate_row,
)
from bijux_pollenomics.analysis.lra_validation.evaluation.prediction_product.interval_provenance import (
    ledger_rows,
    validate_interval_row,
)
from bijux_pollenomics.analysis.lra_validation.experiments import (
    prepare_spatial_block_predictions,
    read_spatial_block_predictions,
)
from bijux_pollenomics.analysis.lra_validation.experiments.configuration import (
    FITTED_METHOD,
    TRAINING_MEAN_METHOD,
)
from bijux_pollenomics.analysis.lra_validation.observation_uncertainty.block_contracts import (
    BlockEffortDeclaration,
    BlockObservationUncertaintyPlan,
)
from bijux_pollenomics.analysis.lra_validation.observation_uncertainty.block_workflow import (
    generate_block_pollen_observation_uncertainty,
)
from ...experiments.fitted.test_admission import block_payload
from ..prediction_product.test_product import _protocols
from .test_standard import _evaluation_row, _store_effort


def test_real_block_pair_has_one_policy_and_individual_ledger_rows(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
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
    request = block_payload(inputs)
    predictions = prepare_spatial_block_predictions(
        request,
        input_root=inputs,
        cache_root=tmp_path / "cache",
        destination=tmp_path / "predictions",
        workers=1,
    )
    _, _, folds, rows, methods = read_spatial_block_predictions(
        predictions.directory, expected_manifest_sha256=predictions.manifest_sha256
    )
    entries = []
    for fold_id, fold in sorted(folds.items()):
        for record_id in cast(list[str], fold["test_record_ids"]):
            path, sha = _store_effort(tmp_path / "effort", record_id, 10)
            for method in methods:
                entries.append(
                    BlockEffortDeclaration(
                        fold_id,
                        record_id,
                        "test-bin",
                        method,
                        ("Alnus", "Betula"),
                        10,
                        len(entries),
                        path,
                        sha,
                    )
                )
    plan = BlockObservationUncertaintyPlan(
        predictions.manifest_sha256, tuple(entries), 10, 0.9
    )
    uncertainty = generate_block_pollen_observation_uncertainty(
        predictions.directory,
        plan,
        evidence_root=tmp_path / "effort",
        destination=tmp_path / "uncertainty",
    )
    pair = next(
        (fold, record)
        for fold, record, method in rows
        if method == FITTED_METHOD and (fold, record, TRAINING_MEAN_METHOD) in rows
    )
    frozen = []
    for method in (FITTED_METHOD, TRAINING_MEAN_METHOD):
        source = rows[(*pair, method)]
        frozen.append(
            freeze_authenticated_block_pollen_interval(
                _evaluation_row(source, method),
                predictions=predictions.directory,
                expected_prediction_manifest_sha256=predictions.manifest_sha256,
                uncertainty=uncertainty.directory,
                expected_uncertainty_manifest_sha256=uncertainty.manifest_sha256,
            )
        )
    protocol = _protocols()[1]
    scope = replace(protocol.scope, taxa=("Alnus", "Betula"))
    cell = replace(
        protocol.policy.cells[2],
        interval_profile_id=f"{AUTHENTICATED_BLOCK_CONDITIONAL_INTERVAL_PROFILE}:{uncertainty.manifest_sha256}",
    )
    ledger = ledger_rows(
        (uncertainty.directory / "manifest.json").read_text(),
        policy=cell.interval_profile_id,
        expected_sha256=uncertainty.manifest_sha256,
        expected_parent_sha256=predictions.manifest_sha256,
    )
    for row in frozen:
        validate_row(row, protocol_id="spatial_block", cell=cell, scope=scope)
        validate_interval_row(row, ledger, protocol_id="spatial_block")
    assert frozen[0].interval.profile_id != frozen[1].interval.profile_id

    # Derive the reader's frozen scope from the controlled fixture's exact
    # parent ownership and lineage; this does not authenticate source reality.
    group_by_record = {
        str(parent["record_id"]): str(parent["group_id"]) for parent in rows.values()
    }
    exemplar = {str(parent["record_id"]): parent for parent in rows.values()}
    sites = []
    for item in request["sites"]:
        record = item["record_id"]
        parent = exemplar[record]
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
        sites.append(
            EvaluationSite(
                record,
                record,
                group_by_record[record],
                item["block_id"],
                "test-bin",
                (),
                f"vegetation:{record}",
                f"pollen:{record}",
                support,
            )
        )
    graph = {record: () for record in group_by_record}
    external = {}
    for parent in rows.values():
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
            values = tuple(sorted(values))
            assert key not in graph or graph[key] == values
            graph[key] = values
        for key in source["training_external_ids"]:
            role = (
                "training_derived_product"
                if key.startswith("experiment-fit:")
                else "fixed_parameter"
            )
            external[key] = ExternalInput(key, role, key.split(":", 1)[1], None)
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
        "synthetic-block",
        tuple(sites),
        typed_folds,
        tuple(graph.items()),
        ("Alnus", "Betula"),
        external_inputs=tuple(external.values()),
    )
    adapted = adapt_authenticated_spatial_block_withheld_pollen_rows(
        predictions.directory,
        expected_prediction_manifest_sha256=predictions.manifest_sha256,
        uncertainty=uncertainty.directory,
        expected_uncertainty_manifest_sha256=uncertainty.manifest_sha256,
        scope=real_scope,
    )
    assert len(adapted) == len(rows)
    for row in adapted:
        validate_row(row, protocol_id="spatial_block", cell=cell, scope=real_scope)
        validate_interval_row(row, ledger, protocol_id="spatial_block")
