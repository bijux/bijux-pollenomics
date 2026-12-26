"""Unsent requests preserve evidence scope and never assume source permissions."""

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.swedish_source_use.requests import (
    prepare_requests,
)


def write(path: Path, data: object) -> str:
    raw = json.dumps(data, sort_keys=True).encode()
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def test_source_qualified_drafts_and_stale_input_refusal(tmp_path: Path) -> None:
    handles = ("ADRAN", "GARASEL", "LEVEANIE")
    leads = []
    sources = []
    paths = {}
    for index, handle in enumerate(handles):
        doi = f"10.1594/PANGAEA.{index + 1}"
        lead: dict[str, Any] = {
            "core_handle": handle,
            "pangaea_pollen_doi": doi,
            "age_determination_metadata_dois": [],
        }
        if handle == "GARASEL":
            lead["prior_source_processing"] = {"status": "recorded"}
        if handle == "LEVEANIE":
            lead["possible_prior_source_processing"] = {"status": "candidate"}
        leads.append(lead)
        path = tmp_path / f"pangaea-{handle.lower()}-pollen-metadata.jsonld"
        sha = write(
            path,
            {
                "identifier": "https://doi.org/" + doi,
                "creator": {"name": f"Creator {index}"},
                "conditionsOfAccess": "access rights needed",
            },
        )
        sources.append({"file": "epd/" + path.name, "sha256": sha})
        paths[handle] = path
    report = tmp_path / "report.json"
    manifest = tmp_path / "manifest.json"
    report_hash = write(report, {"epd_metadata_screen": {"named_leads": leads}})
    manifest_hash = write(manifest, {"sources": sources})
    result = prepare_requests(report, report_hash, manifest, manifest_hash, paths)
    assert result["status"] == "drafts_not_sent"
    assert [r["prior_processing"] for r in result["requests"]] == [
        "not_established_by_this_metadata",
        "recorded_numeric_processing",
        "possible_same_name_processing_physical_identity_unresolved",
    ]
    assert all(
        r["rights"] == "unassessed" and r["status"] == "draft_not_sent"
        for r in result["requests"]
    )
    paths["ADRAN"].write_bytes(b"altered")
    with pytest.raises(ValueError, match="declared identity"):
        prepare_requests(report, report_hash, manifest, manifest_hash, paths)


def test_incomplete_return_and_declined_release_leave_other_source_rights_unchanged() -> (
    None
):
    from bijux_pollenomics.evidence.source_use.decisions import (
        DecisionRecord,
        SourceIdentity,
        UseRequest,
        assess_use,
    )

    first = SourceIdentity("synthetic:source:1", "a" * 64, "b" * 64)
    second = SourceIdentity("synthetic:source:2", "c" * 64, "d" * 64)

    def record(
        source: SourceIdentity, data_class: str, use: str, state: str
    ) -> DecisionRecord:
        return DecisionRecord(
            f"{source.native_key}:{data_class}:{use}",
            UseRequest(source, data_class, use, "controlled-request"),
            state,
            "preparer",
            "reviewer",
            "independent_reviewer",
            "synthetic-evidence",
        )

    metadata = record(first, "metadata", "internal", "allow")
    declined = record(first, "exports", "public", "deny")
    unrelated = record(second, "counts", "analysis", "allow")

    def verify(_record: DecisionRecord) -> bool:
        return True

    def permitted(
        source: SourceIdentity, kind: str, use: str, records: tuple[DecisionRecord, ...]
    ) -> bool:
        return assess_use(
            UseRequest(source, kind, use, "controlled-request"),
            records,
            context={},
            verify=verify,
        ).allowed

    assert permitted(second, "counts", "analysis", (unrelated,))
    records = (metadata, declined, unrelated)
    assert permitted(first, "metadata", "internal", records)
    assert not permitted(first, "counts", "analysis", records)
    assert not permitted(first, "exports", "public", records)
    assert permitted(second, "counts", "analysis", records)
