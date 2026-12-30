from __future__ import annotations

from dataclasses import asdict

from ....core.files import write_json
from ...contracts.models import DataCollectionSummary
from ...contracts.summary import validate_collection_summary_payload

__all__ = ["write_collection_summary"]


def write_collection_summary(summary: DataCollectionSummary) -> None:
    """Write a machine-readable summary for the collected data tree."""
    payload = asdict(summary)
    payload["output_root"] = str(summary.output_root)
    payload["summary_path"] = str(summary.summary_path)
    payload["collected_sources"] = list(summary.collected_sources)
    payload["source_family_state_rows"] = [
        {**asdict(row), "authority_reasons": list(row.authority_reasons)}
        for row in summary.source_family_state_rows
    ]
    validate_collection_summary_payload(payload)
    write_json(summary.summary_path, payload)
