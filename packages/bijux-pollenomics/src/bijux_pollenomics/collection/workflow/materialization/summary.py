from __future__ import annotations

from dataclasses import asdict
import json
from pathlib import Path

from ....core.files import write_json
from ...contracts.models import DataCollectionSummary
from ...contracts.families.reconciliation import validate_shared_source_family_rows
from ...contracts.summary import validate_collection_summary_payload

__all__ = ["write_collection_summary"]


def write_collection_summary(
    summary: DataCollectionSummary, *, validate_stage: bool = False
) -> None:
    """Write a summary, optionally checking its already-written stage matrix."""
    payload = asdict(summary)
    payload["output_root"] = str(summary.output_root)
    payload["summary_path"] = str(summary.summary_path)
    payload["collected_sources"] = list(summary.collected_sources)
    payload["source_family_state_rows"] = [
        {**asdict(row), "authority_reasons": list(row.authority_reasons)}
        for row in summary.source_family_state_rows
    ]
    validate_collection_summary_payload(payload)
    if validate_stage:
        matrix_path = Path(
            summary.contract_artifacts["source_family_evidence_stage_matrix"]
        )
        matrix = json.loads(matrix_path.read_bytes())
        if not isinstance(matrix, dict):
            raise ValueError("Source-family matrix must be an object")
        validate_shared_source_family_rows(payload, matrix)
    write_json(summary.summary_path, payload)
