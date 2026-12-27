"""Real source-use grants retain conditions and deny changed or unreviewed sources."""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
from typing import Any, cast

import pytest

from bijux_pollenomics.collection.sources.neotoma.source_evidence import NeotomaEvidence
from bijux_pollenomics.evidence.source_use.decisions import (
    DecisionRecord,
    SourceIdentity,
    UseRequest,
)
from bijux_pollenomics_dev.source_completion.pollen_count_balance.access import (
    capture_access,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use import neotoma_public


def test_count_access_retains_each_grant_and_refuses_missing_and_denied_sources(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def encode(value: Any) -> bytes:
        return json.dumps(value, sort_keys=True).encode()

    def dataset(identity: int) -> dict[str, Any]:
        return {
            "datasetid": identity,
            "database": "European Pollen Database",
            "doi": ["10.21233/synthetic"],
            "samples": [{"sampleid": identity * 10, "datum": [{"value": 2}]}],
        }

    def site(identity: int) -> dict[str, Any]:
        return {
            "siteid": identity,
            "collectionunit": {
                "collectionunitid": identity,
                "dataset": dataset(identity),
            },
        }

    policy = b"synthetic publisher policy"
    policy_hash = sha256(policy).hexdigest()
    monkeypatch.setattr(neotoma_public, "_POLICY_SHA256", policy_hash)
    (tmp_path / "policy.html").write_bytes(policy)
    part = encode({"rows": [{"site": site(i)} for i in (1, 2, 3)]})
    (tmp_path / "part-001.json").write_bytes(part)

    class Evidence:
        raw_root = tmp_path
        raw_files = (("part-001.json", sha256(part).hexdigest()),)

        def assert_unchanged(self) -> None:
            assert (self.raw_root / "part-001.json").read_bytes() == part

        def manifest(self) -> dict[str, str]:
            return {"source_snapshot_id": "sha256:" + "a" * 64}

    responses = {
        i: encode({"status": "success", "data": [{"site": site(i)}]}) for i in (1, 2)
    }
    for identity, body in responses.items():
        (tmp_path / f"{identity}.json").write_bytes(body)
    receipt = encode(
        {
            "policy_sha256": policy_hash,
            "results": [
                {
                    "dataset_id": i,
                    "url": f"https://api.neotomadb.org/v2.0/data/downloads/{i}",
                    "http_status": 200,
                    "response_sha256": sha256(body).hexdigest(),
                }
                for i, body in responses.items()
            ]
            + [{"dataset_id": 3, "result": "unresolved"}],
        }
    )
    (tmp_path / "capture.json").write_bytes(receipt)
    denial = DecisionRecord(
        "deny-derived",
        UseRequest(
            SourceIdentity(
                "neotoma:dataset:2", "a" * 64, sha256(responses[2]).hexdigest()
            ),
            "counts",
            "derivative",
            "swedish-count-balance",
        ),
        "deny",
        "preparer",
        "reviewer",
        "independent_reviewer",
        "evidence",
    )
    access = capture_access(
        cast(NeotomaEvidence, Evidence()),
        (1, 2, 3),
        policy=tmp_path / "policy.html",
        capture_receipt=tmp_path / "capture.json",
        trusted_capture_sha256=sha256(receipt).hexdigest(),
        public_responses=tmp_path,
        reviewer_records=(denial,),
    )
    assert set(access.permitted) == {1}
    assert access.refusals == {
        2: "review_decision_or_condition_refused",
        3: "source_or_public_capture_unavailable",
    }
    authorities = access.receipt()["permitted"]["neotoma:dataset:1"]["authorities"]
    assert {
        (item["request"]["data_class"], item["request"]["use"]) for item in authorities
    } == {
        ("counts", "analysis"),
        ("counts", "internal"),
        ("counts", "derivative"),
        ("exports", "internal"),
    }
    assert all(
        ("attribution", "required") in item["conditions"] for item in authorities
    )
    (tmp_path / "1.json").write_bytes(b"changed")
    with pytest.raises(ValueError, match="authority changed"):
        access.assert_unchanged()
