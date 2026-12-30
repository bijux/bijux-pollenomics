"""Durable operational receipts for aDNA source acquisition."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import tempfile
from typing import Literal, TypedDict
from urllib.parse import urlsplit

from bijux_pollenomics.adna.workflow.paths import adna_root
from bijux_pollenomics.adna.workflow.source_artifacts import _atomic_replace_bytes

TransportPolicy = Literal["built_in", "caller_managed"]
Outcome = Literal["attempted", "succeeded", "refused", "unavailable"]
PublicationStatus = Literal[
    "in_progress", "refused", "failed", "published", "no_new_captures"
]


class SourceAcquisitionReport(TypedDict):
    schema_version: str
    receipt_path: str
    started_at_utc: str
    attempted_count: int
    outcomes: dict[Outcome, int]
    capture_publication_status: PublicationStatus


class AcquisitionReceipts:
    """Each request is recorded before I/O and finalized in the same receipt."""

    def __init__(self, output_root: Path, started_at_utc: str) -> None:
        parent = adna_root(output_root) / "source-acquisition-receipts"
        parent.mkdir(parents=True, exist_ok=True)
        self.run_path = Path(tempfile.mkdtemp(prefix="run-", dir=parent))
        self.output_root = output_root
        self.started_at_utc = started_at_utc
        self.counts: dict[Outcome, int] = {
            "attempted": 0,
            "succeeded": 0,
            "refused": 0,
            "unavailable": 0,
        }
        self.finish("in_progress")

    def start(
        self,
        logical_path: Path,
        source_url: str,
        *,
        metadata: dict[str, object],
        transport_policy: TransportPolicy,
    ) -> tuple[Path, dict[str, object]]:
        attempt_number = sum(self.counts.values()) + 1
        path = self.run_path / f"attempt-{attempt_number:06d}.json"
        try:
            provider = urlsplit(source_url).hostname
        except ValueError:
            provider = None
        rights_claims = {
            key: value
            for key in (
                "license_name",
                "license_url",
                "license_evidence_url",
                "license_note",
            )
            if isinstance((value := metadata.get(key)), str) and value.strip()
        }
        row: dict[str, object] = {
            "schema_version": "adna-source-acquisition-attempt.v2",
            "attempt_number": attempt_number,
            "logical_path": logical_path.relative_to(self.output_root).as_posix(),
            "provider_host": provider,
            "transport_policy": transport_policy,
            "request_sha256": hashlib.sha256(source_url.encode()).hexdigest(),
            "source_rights_claims": rights_claims,
            "rights_review": "not_established_by_acquisition",
            "outcome": "attempted",
        }
        _write_receipt(path, row)
        self.counts["attempted"] += 1
        return path, row

    def record(
        self,
        path: Path,
        row: dict[str, object],
        outcome: Outcome,
        **details: object,
    ) -> None:
        _write_receipt(path, {**row, **details, "outcome": outcome})
        self.counts["attempted"] -= 1
        self.counts[outcome] += 1

    def finish(self, status: PublicationStatus) -> SourceAcquisitionReport:
        path = self.run_path / "summary.json"
        summary: SourceAcquisitionReport = {
            "schema_version": "adna-source-acquisition-run.v1",
            "receipt_path": path.relative_to(self.output_root).as_posix(),
            "started_at_utc": self.started_at_utc,
            "attempted_count": sum(self.counts.values()),
            "outcomes": self.counts.copy(),
            "capture_publication_status": status,
        }
        _write_receipt(path, summary)
        return summary


def _write_receipt(path: Path, payload: object) -> None:
    content = json.dumps(payload, indent=2, allow_nan=False) + "\n"
    _atomic_replace_bytes(path, content.encode())
