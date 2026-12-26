"""Capture refuses missing authority and source/screen owner mutations."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from bijux_pollenomics.collection.sources.neotoma.relational.chronology import (
    build_age_claim,
)
from bijux_pollenomics.evidence.source_use.materialization import SourceUseRefusal
from bijux_pollenomics_dev.source_completion.swedish_recent_ages import capture


def test_capture_requires_all_scoped_sources_before_review(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    age = {"age": -7.4, "agetype": "Calibrated radiocarbon years BP"}
    owner = {
        "site_id": "neotoma:site:1",
        "collection_unit_id": "neotoma:collection-unit:2",
        "dataset_id": "neotoma:dataset:3",
        "country_code": "SE",
    }
    sample = {"sample_id": "neotoma:sample:4", **owner}
    decision = {
        **sample,
        "screen_status": "refused",
        "lra_admission_status": "refused",
        "reason_codes": ["no_sample_owned_comparable_typed_age"],
        "count_candidate_observations": 0,
    }
    claim = build_age_claim(
        age,
        occurrence=1,
        sample_id=sample["sample_id"],
        dataset_id=owner["dataset_id"],
        collection_unit_id=owner["collection_unit_id"],
        site_id=owner["site_id"],
        country_code="SE",
        default_source_id=None,
        chronology_ids_by_source={},
        source_snapshot_id="source",
        build_id="build",
        orphans=[],
    )
    unit = {
        "collection_unit_id": owner["collection_unit_id"],
        "site_id": owner["site_id"],
        "source_payload": {"colldate": "1997-02-01"},
    }
    manifest_bytes = b"normalized"
    screen = {
        "source_snapshot_id": "source",
        "normalized_build_id": "build",
        "raw_manifest_sha256": "raw",
        "normalized_manifest_sha256": sha256(manifest_bytes).hexdigest(),
        "sample_decisions": [decision],
    }
    screen_bytes = json.dumps(screen).encode()
    path = tmp_path / "screen.json"
    path.write_bytes(screen_bytes)
    surfaces: dict[str, list[dict[str, Any]]] = {
        "samples": [sample],
        "age_claims": [claim],
        "collection_units": [unit],
        "chronologies": [],
    }

    class Evidence:
        raw_files = (("manifest.json", "raw"),)
        owner_evidence_status = "legacy_unverified"

        def __init__(self) -> None:
            self.manifest_bytes = manifest_bytes

        def manifest(self) -> dict[str, str]:
            return {"source_snapshot_id": "source", "build_id": "build"}

        def rows(self, surface: str) -> list[Any]:
            return [
                SimpleNamespace(payload=lambda value=value: deepcopy(value))
                for value in surfaces[surface]
            ]

        def assert_unchanged(self) -> None:
            pass

    fields = {
        "site_id": 1,
        "collection_unit_id": 2,
        "dataset_id": 3,
        "sample_ages": {"4": {"present": True, "value": [age]}},
        "collection_date": {"present": True, "value": "1997-02-01"},
    }
    result = SimpleNamespace(
        value=fields,
        plan=SimpleNamespace(sources=(), purpose="swedish-chronology-review"),
        authorities=(),
    )
    monkeypatch.setattr(capture, "read_neotoma_evidence", lambda *_args: Evidence())
    monkeypatch.setattr(
        capture, "materialize_selected_chronology", lambda *_a, **_k: ({3: result}, {})
    )
    args: dict[str, Any] = {
        "policy_bytes": b"policy",
        "capture_receipt_bytes": b"receipt",
        "trusted_capture_sha256": "capture",
        "public_responses": {},
        "historical_records": tmp_path,
    }
    account = capture.capture_signed_frame(
        tmp_path, tmp_path, path, sha256(screen_bytes).hexdigest(), **args
    )
    assert account["review"]["sample_routes"] == {"refused:negative_source_point": 1}
    protocol = tmp_path / "protocol.json"
    protocol.write_bytes(b"{}")
    with pytest.raises(ValueError, match="protocol differs"):
        capture.capture_signed_frame(
            tmp_path,
            tmp_path,
            path,
            sha256(screen_bytes).hexdigest(),
            transfer_protocol_path=protocol,
            transfer_protocol_sha256="a" * 64,
            **args,
        )
    monkeypatch.setattr(
        capture,
        "materialize_selected_chronology",
        lambda *_a, **_k: ({}, {3: "review_decision_or_condition_refused"}),
    )
    with pytest.raises(SourceUseRefusal):
        capture.capture_signed_frame(
            tmp_path, tmp_path, path, sha256(screen_bytes).hexdigest(), **args
        )
    monkeypatch.setattr(
        capture, "materialize_selected_chronology", lambda *_a, **_k: ({3: result}, {})
    )
    surfaces["age_claims"][0]["chronology_id"] = "neotoma:chronology:2:999"
    with pytest.raises(ValueError, match="chronology owner"):
        capture.capture_signed_frame(
            tmp_path, tmp_path, path, sha256(screen_bytes).hexdigest(), **args
        )
    surfaces["age_claims"][0]["chronology_id"] = None
    surfaces["collection_units"][0]["site_id"] = "neotoma:site:99"
    with pytest.raises(ValueError, match="collection date owner"):
        capture.capture_signed_frame(
            tmp_path, tmp_path, path, sha256(screen_bytes).hexdigest(), **args
        )
