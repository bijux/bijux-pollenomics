"""Replay each interval against the exact retained uncertainty manifest."""

from __future__ import annotations

import hashlib
import json
from typing import cast

from ...contracts import canonical_json, manifest_sha256
from ...experiments.configuration import BLOCK_PROFILE, FITTED_PROFILE
from ..contracts import EvaluationRow, digest, refuse
from ..interval_profiles import (
    AUTHENTICATED_CONDITIONAL_INTERVAL_PROFILE,
    authenticated_common_profile,
)


def ledger_rows(
    raw: object, *, policy: str, expected_sha256: str, expected_parent_sha256: str
) -> dict[tuple[str, str, str], dict[str, object]]:
    """Bind a ledger's exact bytes and preserve its unique declared unit keys."""
    common = authenticated_common_profile(policy)
    if common is None or common[1] != expected_sha256 or not isinstance(raw, str):
        refuse("Interval policy differs from the pinned uncertainty ledger")
    try:
        encoded = raw.encode("utf-8")
    except UnicodeEncodeError as exc:
        refuse(f"Uncertainty manifest witness is not UTF-8: {exc}")
    if hashlib.sha256(encoded).hexdigest() != expected_sha256:
        refuse("Interval uncertainty manifest bytes differ from their pin")
    grouped = common[0] == AUTHENTICATED_CONDITIONAL_INTERVAL_PROFILE
    try:
        manifest = json.loads(raw)
        payload = manifest["scientific_payload"]
        rows = payload["rows"]
        if (
            not isinstance(manifest, dict)
            or not isinstance(payload, dict)
            or not isinstance(rows, list)
            or manifest.get("phase") != "observation_uncertainty"
            or manifest.get("schema_version") != "lra-experiment-product.v1"
            or manifest.get("profile") != (FITTED_PROFILE if grouped else BLOCK_PROFILE)
            or manifest.get("status") != "generated_exploratory"
            or manifest.get("scientific_acceptance") != "not_evaluated"
            or manifest.get("scientific_content_sha256") != manifest_sha256(payload)
            or payload.get("schema_version")
            != (
                "lra-observation-uncertainty.v1"
                if grouped
                else "lra-spatial-block-observation-uncertainty.v1"
            )
            or payload.get("prediction_manifest_sha256") != expected_parent_sha256
            or payload.get("uncertainty_scope")
            != "conditional_observation_process_only"
        ):
            raise ValueError("uncertainty manifest fields differ")
        indexed: dict[tuple[str, str, str], dict[str, object]] = {}
        for item in rows:
            if not isinstance(item, dict) or not isinstance(item.get("entry"), dict):
                raise ValueError("malformed uncertainty row")
            entry = item["entry"]
            key = (entry.get("fold_id"), entry.get("record_id"), entry.get("method"))
            if any(not isinstance(value, str) or not value for value in key):
                raise ValueError("malformed uncertainty row identity")
            typed_key = cast(tuple[str, str, str], key)
            if typed_key in indexed:
                raise ValueError("duplicate uncertainty row identity")
            indexed[typed_key] = item
        return indexed
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        refuse(f"Malformed retained uncertainty ledger: {exc}")


def validate_interval_row(
    row: EvaluationRow,
    ledger: dict[tuple[str, str, str], dict[str, object]],
    *,
    protocol_id: str,
) -> None:
    """Require the exact unit, result identity and interval values from the ledger."""
    if protocol_id not in {"grouped_outer", "spatial_block"}:
        refuse("Unsupported interval ledger protocol")
    item = ledger.get((row.fold_id, row.record_id, row.model_id))
    if item is None:
        refuse("Prediction interval has no uncertainty ledger row")
    if row.status != "predicted":
        prefixes: tuple[str, ...]
        if protocol_id == "grouped_outer":
            reason_codes = {
                "prediction_refused": "parent_prediction_not_generated",
                "not_run": "observation_generation_interrupted",
            }
            prefixes = ("parent_refused:", "parent_not_run:")
            parent_matches = True
        else:
            reason_codes = {
                "parent_refused": "parent_prediction_refused",
                "parent_not_run": "parent_prediction_not_run",
            }
            status = item.get("status")
            expected_parent = "refused" if status == "parent_refused" else "not_run"
            prefixes = (f"parent_{expected_parent}:",)
            parent_matches = item.get("parent_status") == expected_parent
        raw_status = item.get("status")
        expected_reason = (
            reason_codes.get(raw_status) if isinstance(raw_status, str) else None
        )
        if (
            expected_reason is None
            or item.get("reason_code") != expected_reason
            or "prediction_sha256" not in item
            or item["prediction_sha256"] is not None
            or not parent_matches
            or any(
                field not in item or item[field] is not None
                for field in (
                    "engine_result",
                    "engine_result_sha256",
                    "engine_result_canonical_json",
                )
            )
            or not isinstance(row.reason, str)
            or not any(
                row.reason.startswith(prefix) and row.reason != prefix
                for prefix in prefixes
            )
        ):
            refuse("Failed prediction differs from its uncertainty ledger status")
        return
    if item.get("status") != "generated" or row.interval is None:
        refuse("Prediction interval has no generated uncertainty ledger row")
    result = item.get("engine_result")
    if not isinstance(result, dict):
        refuse("Prediction interval lacks its retained engine result")
    try:
        result_id = item["engine_result_sha256"]
        prediction_id = digest(cast(str, item.get("prediction_sha256")))
        declaration = result["declaration"]
        bounds = result["marginal_predictive_intervals"]
        if (
            not isinstance(result_id, str)
            or not isinstance(declaration, dict)
            or not isinstance(bounds, dict)
            or row.interval.profile_id.rsplit(":", 1)[-1] != result_id
            or item.get("engine_result_canonical_json") != canonical_json(result)
            or manifest_sha256(result) != result_id
            or declaration.get("prediction_sha256") != prediction_id
            or declaration.get("input_pollen_fraction") != dict(row.prediction or ())
            or (
                row.interval.conditioning_effort is not None
                and (
                    type(declaration.get("effort")) is not int
                    or declaration.get("effort") != row.interval.conditioning_effort
                )
            )
            or declaration.get("coverage") != row.interval.nominal_coverage
            or declaration.get("taxa") != [taxon for taxon, _, _ in row.interval.limits]
            or set(bounds) != {taxon for taxon, _, _ in row.interval.limits}
            or any(
                not isinstance(bounds[taxon], dict)
                or bounds[taxon].get("lower_fraction") != lower
                or bounds[taxon].get("upper_fraction") != upper
                for taxon, lower, upper in row.interval.limits
            )
        ):
            refuse("Prediction interval differs from its uncertainty ledger row")
    except (KeyError, TypeError, ValueError) as exc:
        refuse(f"Malformed retained uncertainty result: {exc}")
