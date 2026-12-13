"""Replay prediction-parent identity and failure reasons from pinned bytes."""

from __future__ import annotations

import hashlib
import json
from typing import cast

from ...contracts import manifest_sha256
from ...experiments.configuration import BLOCK_PROFILE, FITTED_METHOD, FITTED_PROFILE
from ..contracts import EvaluationRow, digest, refuse


def parent_rows(
    raw: object, *, expected_sha256: str, protocol_id: str
) -> dict[tuple[str, str, str], dict[str, object]]:
    """Recover unique parent terminals from one byte-pinned prediction manifest."""
    if protocol_id not in {"grouped_outer", "spatial_block"} or not isinstance(
        raw, str
    ):
        refuse("Malformed retained prediction parent witness")
    try:
        if hashlib.sha256(raw.encode("utf-8")).hexdigest() != expected_sha256:
            refuse("Prediction parent manifest bytes differ from their pin")
        manifest = json.loads(raw)
        scientific = manifest["scientific_payload"]
        predicted = scientific["predictions"]
        failures = scientific["failures"]
        if (
            not isinstance(manifest, dict)
            or not isinstance(scientific, dict)
            or not isinstance(predicted, list)
            or not isinstance(failures, list)
            or manifest.get("schema_version") != "lra-experiment-product.v1"
            or manifest.get("phase") != "predictions"
            or manifest.get("profile")
            != (FITTED_PROFILE if protocol_id == "grouped_outer" else BLOCK_PROFILE)
            or manifest.get("status") != "generated_exploratory"
            or manifest.get("scientific_acceptance") != "not_evaluated"
            or manifest.get("scientific_content_sha256") != manifest_sha256(scientific)
        ):
            raise ValueError("prediction parent fields differ")
        indexed: dict[tuple[str, str, str], dict[str, object]] = {}
        for item in predicted:
            if not isinstance(item, dict):
                raise ValueError("malformed parent prediction")
            key = (item.get("fold_id"), item.get("record_id"), item.get("method"))
            if any(not isinstance(value, str) or not value for value in key):
                raise ValueError("malformed parent prediction identity")
            typed_key = cast(tuple[str, str, str], key)
            if typed_key in indexed or manifest_sha256(
                {k: v for k, v in item.items() if k != "prediction_manifest_sha256"}
            ) != digest(cast(str, item.get("prediction_manifest_sha256"))):
                raise ValueError("duplicate or altered parent prediction")
            indexed[typed_key] = {"status": "predicted", "row": item}
        for item in failures:
            if not isinstance(item, dict):
                raise ValueError("malformed parent failure")
            if protocol_id == "grouped_outer":
                records = item.get("record_ids")
                if not isinstance(records, list) or len(records) != 1:
                    raise ValueError("grouped parent failure target differs")
                record = records[0]
            else:
                record = item.get("record_id")
            key = (item.get("fold_id"), record, item.get("method"))
            status, reason = item.get("status"), item.get("reason_code")
            if (
                any(not isinstance(value, str) or not value for value in key)
                or status not in {"refused", "not_run"}
                or not isinstance(reason, str)
                or not reason.strip()
            ):
                raise ValueError("malformed parent failure identity")
            typed_key = cast(tuple[str, str, str], key)
            if typed_key in indexed:
                raise ValueError("duplicate parent terminal")
            indexed[typed_key] = {"status": status, "reason": reason}
        return indexed
    except (
        KeyError,
        TypeError,
        ValueError,
        UnicodeEncodeError,
        json.JSONDecodeError,
    ) as exc:
        refuse(f"Malformed retained prediction parent: {exc}")


def validate_parent_row(
    row: EvaluationRow,
    parent: dict[tuple[str, str, str], dict[str, object]],
    ledger: dict[tuple[str, str, str], dict[str, object]],
) -> None:
    """Bind the exact outcome-free terminal and uncertainty parent digest."""
    key = (row.fold_id, row.record_id, row.model_id)
    terminal = parent.get(key)
    observation = ledger.get(key)
    if terminal is None or observation is None:
        refuse(
            "Prediction row is missing from its retained parent or uncertainty ledger"
        )
    if row.status != "predicted":
        if (
            terminal.get("status") not in {"refused", "not_run"}
            or row.reason != f"parent_{terminal['status']}:{terminal['reason']}"
        ):
            refuse("Failed prediction reason differs from its retained parent")
        return
    source = terminal.get("row")
    if (
        terminal.get("status") != "predicted"
        or not isinstance(source, dict)
        or row.source_model is None
    ):
        refuse("Prediction row differs from its retained parent terminal")
    model_digest = source.get(
        "model_sha256" if row.model_id == FITTED_METHOD else "baseline_model_sha256"
    )
    if (
        observation.get("prediction_sha256") != source.get("prediction_manifest_sha256")
        or source.get("pollen_fraction") != dict(row.prediction or ())
        or model_digest != row.source_model.sha256
    ):
        refuse("Prediction row differs from its retained parent identity")
