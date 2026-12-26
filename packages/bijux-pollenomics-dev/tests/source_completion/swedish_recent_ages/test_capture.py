"""Screen and source authority must remain bound throughout the capture."""

from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest

from bijux_pollenomics_dev.source_completion.swedish_recent_ages import capture as owner

from .test_review import fixture


class _Row:
    def __init__(self, value: dict[str, Any]) -> None:
        self.value = value

    def payload(self) -> dict[str, Any]:
        return self.value


class _Evidence:
    def __init__(self) -> None:
        self.manifest_bytes = b'{"source_snapshot_id":"source","build_id":"build"}'
        self.raw_files = (("manifest.json", "a" * 64),)
        self.owner_evidence_status = "legacy_unverified"
        self.checks = 0
        samples, decisions, claims = fixture()
        self.data = {
            "samples": samples,
            "age_claims": claims,
            "collection_units": [
                {
                    "collection_unit_id": "unit",
                    "site_id": "site",
                    "country_code": "SE",
                    "source_payload": {"colldate": "1997-02-01"},
                }
            ],
        }
        self.decisions = [
            {
                **row,
                "observation_count": 1,
                "count_candidate_observations": 1,
                "pollen_count_observations": 1,
                "owned_comparable_age_claim_ids": [],
                "reason_codes": [],
            }
            for row in decisions
        ]

    def manifest(self) -> dict[str, Any]:
        return cast(dict[str, Any], json.loads(self.manifest_bytes))

    def rows(self, name: str) -> list[_Row]:
        return [_Row(row) for row in self.data[name]]

    def assert_unchanged(self) -> None:
        self.checks += 1


def inputs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[_Evidence, dict[str, Any], Path, str]:
    evidence = _Evidence()
    screen = {
        "source_snapshot_id": "source",
        "normalized_build_id": "build",
        "raw_manifest_sha256": "a" * 64,
        "normalized_manifest_sha256": hashlib.sha256(
            evidence.manifest_bytes
        ).hexdigest(),
        "sample_decisions": deepcopy(evidence.decisions),
    }
    path = tmp_path / "screen.json"
    payload = json.dumps(screen).encode()
    path.write_bytes(payload)
    monkeypatch.setattr(owner, "read_neotoma_evidence", lambda *_: evidence)
    monkeypatch.setattr(
        owner,
        "assess_neotoma_pollen_screen",
        lambda _: SimpleNamespace(
            as_dict=lambda: {"sample_decisions": evidence.decisions}
        ),
    )
    return evidence, screen, path, hashlib.sha256(payload).hexdigest()


def test_capture_reconciles_and_leaves_source_rights_unresolved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    evidence, _, path, digest = inputs(tmp_path, monkeypatch)
    result = owner.capture(tmp_path, tmp_path, path, digest)
    assert result["rights"] == "unresolved_for_age_model_and_derivative_use"
    assert result["review"]["sample_routes"] == {
        "refused:negative_source_point": 1,
        "necessary_candidate:nonnegative_point_crossing_zero": 1,
    }
    assert result["review"]["lra_admitted_samples"] == 0
    assert evidence.checks == 1


def test_capture_refuses_rehashed_screen_decision_not_in_source(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, screen, path, _ = inputs(tmp_path, monkeypatch)
    screen["sample_decisions"][0]["sample_id"] = "other"
    body = json.dumps(screen).encode()
    path.write_bytes(body)
    with pytest.raises(ValueError, match="source-replayed"):
        owner.capture(tmp_path, tmp_path, path, hashlib.sha256(body).hexdigest())


def test_capture_refuses_changed_collection_unit_owner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    evidence, _, path, digest = inputs(tmp_path, monkeypatch)
    evidence.data["collection_units"][0]["site_id"] = "other"
    with pytest.raises(ValueError, match="Collection date owner"):
        owner.capture(tmp_path, tmp_path, path, digest)
