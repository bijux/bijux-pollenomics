"""Chronology permission remains independent of count permission."""

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest

from bijux_pollenomics.collection.sources.neotoma.source_evidence import NeotomaEvidence
from bijux_pollenomics.evidence.source_use.decisions import (
    DecisionRecord,
    SourceIdentity,
    UseRequest,
)
from bijux_pollenomics.evidence.source_use.materialization import InternalResult
from bijux_pollenomics_dev.source_completion.swedish_source_use import (
    neotoma_chronology,
)
from bijux_pollenomics_dev.source_completion.swedish_whole_site_recovery.chronology_source import (
    bind_chronology,
)
from bijux_pollenomics_dev.source_completion.swedish_whole_site_recovery.roster import (
    whole_site_roster,
)


def _json(value: object) -> bytes:
    return json.dumps(value, sort_keys=True).encode()


def test_independent_chronology_grant_and_refusal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    policy = b"controlled source policy"
    monkeypatch.setattr(
        neotoma_chronology, "_POLICY_SHA256", hashlib.sha256(policy).hexdigest()
    )
    site = {
        "siteid": 10,
        "collectionunit": {
            "collectionunitid": 20,
            "chronologies": [],
            "dataset": {
                "datasetid": 1,
                "database": "European Pollen Database",
                "doi": ["10.21233/example"],
                "samples": [{"sampleid": 30, "depth": 1, "ages": []}],
            },
        },
    }
    part = _json({"rows": [{"site": site}]})
    (tmp_path / "part-001.json").write_bytes(part)
    native_sample = {
        "sample_id": "neotoma:sample:30",
        "site_id": "neotoma:site:10",
        "collection_unit_id": "neotoma:collection-unit:20",
        "dataset_id": "neotoma:dataset:1",
        "source_depth": 1,
        "source_thickness": None,
        "source_analysis_unit_id": None,
        "source_payload": {"depth": 1},
    }

    class Row:
        def payload(self) -> dict[str, Any]:
            return native_sample

    class Evidence:
        calls: list[str] = []
        raw_root = tmp_path
        raw_files = (("part-001.json", hashlib.sha256(part).hexdigest()),)

        def assert_unchanged(self) -> None:
            assert (
                hashlib.sha256((tmp_path / "part-001.json").read_bytes()).hexdigest()
                == self.raw_files[0][1]
            )

        def manifest(self) -> dict[str, str]:
            return {"source_snapshot_id": "sha256:" + "a" * 64}

        def rows(self, surface: str) -> list[Row]:
            self.calls.append(surface)
            return [Row()] if surface == "samples" else []

    raw_evidence = Evidence()
    evidence = cast(NeotomaEvidence, raw_evidence)
    public = _json({"status": "success", "data": [{"site": site}]})
    receipt = _json(
        {
            "policy_sha256": hashlib.sha256(policy).hexdigest(),
            "results": [
                {
                    "dataset_id": 1,
                    "url": "https://api.neotomadb.org/v2.0/data/downloads/1",
                    "http_status": 200,
                    "response_sha256": hashlib.sha256(public).hexdigest(),
                }
            ],
        }
    )
    arguments: dict[str, Any] = {
        "policy_bytes": policy,
        "capture_receipt_bytes": receipt,
        "trusted_capture_sha256": hashlib.sha256(receipt).hexdigest(),
        "public_responses": {1: public},
    }
    sample = {
        **native_sample,
        "country_code": "SE",
        "retained_screen_status": "refused",
        "source_use_status": "blocked",
    }
    roster = whole_site_roster([sample])
    granted, refused = neotoma_chronology.materialize_public_chronology(
        evidence, {1: (30,)}, **arguments
    )
    result = bind_chronology(evidence, roster, granted, refused)["neotoma:dataset:1"]
    assert result["status"] == "permitted"
    assert result["samples"]["neotoma:sample:30"]["claims"] == []
    assert result["sample_support"]["30"]["depth"]["value"] == 1
    foreign = SourceIdentity(
        "neotoma:dataset:2", "a" * 64, hashlib.sha256(public).hexdigest()
    )
    altered = cast(
        InternalResult,
        SimpleNamespace(
            plan=SimpleNamespace(
                purpose="swedish-chronology-review", sources=(foreign,)
            ),
            value=granted[1].value,
        ),
    )
    with pytest.raises(ValueError, match="different source"):
        bind_chronology(evidence, roster, {1: altered}, {})
    identity = SourceIdentity(
        "neotoma:dataset:1", "a" * 64, hashlib.sha256(public).hexdigest()
    )
    deny = DecisionRecord(
        "deny-age",
        UseRequest(identity, "chronology", "derivative", "swedish-chronology-review"),
        "deny",
        "preparer",
        "reviewer",
        "independent_reviewer",
        "review-evidence",
    )
    granted, refused = neotoma_chronology.materialize_public_chronology(
        evidence, {1: (30,)}, **arguments, reviewer_records=(deny,)
    )
    roster = whole_site_roster([{**sample, "source_use_status": "permitted"}])
    raw_evidence.calls.clear()
    result = bind_chronology(evidence, roster, granted, refused)["neotoma:dataset:1"]
    assert raw_evidence.calls == []
    assert result == {
        "status": "refused",
        "reason": "review_decision_or_condition_refused",
    }


def test_new_authority_file_cannot_appear_after_capture(tmp_path: Path) -> None:
    from bijux_pollenomics_dev.source_completion.swedish_whole_site_recovery.source import (
        SourceReview,
        _projection_digest,
    )

    class StableEvidence:
        def assert_unchanged(self) -> None:
            pass

    register = tmp_path / "register"
    screen = tmp_path / "screen"
    authority = tmp_path / "policy"
    absent = tmp_path / "historical-record"
    for path, value in (
        (register, b"register"),
        (screen, b"screen"),
        (authority, b"policy"),
    ):
        path.write_bytes(value)
    roster = whole_site_roster(
        [
            {
                "sample_id": "neotoma:sample:1",
                "site_id": "neotoma:site:1",
                "collection_unit_id": "neotoma:collection-unit:1",
                "dataset_id": "neotoma:dataset:1",
                "country_code": "SE",
                "retained_screen_status": "refused",
            }
        ]
    )
    captured = SourceReview(
        {},
        roster,
        {},
        cast(NeotomaEvidence, StableEvidence()),
        ((authority, b"policy"),),
        (absent,),
        _projection_digest({}, {}),
        register,
        hashlib.sha256(b"register").hexdigest(),
        screen,
        hashlib.sha256(b"screen").hexdigest(),
    )
    captured.assert_unchanged()
    captured.counts["changed"] = True
    with pytest.raises(ValueError, match="projection changed"):
        captured.assert_unchanged()
    del captured.counts["changed"]
    absent.write_bytes(b"late authority")
    with pytest.raises(ValueError, match="appeared"):
        captured.assert_unchanged()
