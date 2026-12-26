"""A joint source computation requires both independently scoped uses."""

import hashlib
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
from bijux_pollenomics.evidence.source_use.materialization import SourceUseRefusal
from bijux_pollenomics_dev.source_completion.swedish_recent_ages.joint_source import (
    compute_with_joint_source,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use import (
    neotoma_chronology,
    neotoma_public,
)


def test_joint_use_refuses_either_denial_before_computation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    policy = b"synthetic policy"
    digest = hashlib.sha256(policy).hexdigest()
    monkeypatch.setattr(neotoma_public, "_POLICY_SHA256", digest)
    monkeypatch.setattr(neotoma_chronology, "_POLICY_SHA256", digest)
    site = {
        "siteid": 1,
        "collectionunit": {
            "collectionunitid": 2,
            "dataset": {
                "datasetid": 3,
                "database": "European Pollen Database",
                "doi": ["10.21233/example"],
                "samples": [
                    {"sampleid": 4, "ages": [{"age": 19}], "datum": [{"value": 13}]}
                ],
            },
        },
    }

    def encode(obj: object) -> bytes:
        return json.dumps(obj, sort_keys=True).encode()

    part = encode({"rows": [{"site": site}]})
    (tmp_path / "part-001.json").write_bytes(part)

    class Evidence:
        raw_root = tmp_path
        raw_files = (("part-001.json", hashlib.sha256(part).hexdigest()),)

        def assert_unchanged(self) -> None:
            assert (
                hashlib.sha256((tmp_path / "part-001.json").read_bytes()).hexdigest()
                == self.raw_files[0][1]
            )

        def manifest(self) -> dict[str, str]:
            return {"source_snapshot_id": "sha256:" + "a" * 64}

    public = encode({"status": "success", "data": [{"site": site}]})
    receipt = encode(
        {
            "policy_sha256": digest,
            "results": [
                {
                    "dataset_id": 3,
                    "url": "https://api.neotomadb.org/v2.0/data/downloads/3",
                    "http_status": 200,
                    "response_sha256": hashlib.sha256(public).hexdigest(),
                }
            ],
        }
    )
    args: dict[str, Any] = {
        "policy_bytes": policy,
        "capture_receipt_bytes": receipt,
        "trusted_capture_sha256": hashlib.sha256(receipt).hexdigest(),
        "public_responses": {3: public},
    }
    calls: list[bool] = []

    def compute(age: dict[str, Any], counts: dict[int, Any]) -> tuple[int, int]:
        calls.append(True)
        return age["sample_ages"]["4"]["value"][0]["age"], counts[4][0]["value"]

    result = compute_with_joint_source(
        cast(NeotomaEvidence, Evidence()), 3, (4,), compute=compute, **args
    )
    assert result.value == (
        19,
        13,
    )
    assert len(result.chronology_authorities) == 7
    assert len(result.observation_authorities) == 4
    assert calls == [True]
    source = SourceIdentity(
        "neotoma:dataset:3", "a" * 64, hashlib.sha256(public).hexdigest()
    )
    for kind in ("chronology", "counts"):
        denial = DecisionRecord(
            "deny",
            UseRequest(source, kind, "derivative", "swedish-recent-age-cereal-review"),
            "deny",
            "preparer",
            "reviewer",
            "independent_reviewer",
            "evidence",
        )
        with pytest.raises(SourceUseRefusal):
            compute_with_joint_source(
                cast(NeotomaEvidence, Evidence()),
                3,
                (4,),
                compute=compute,
                reviewer_records=(denial,),
                **args,
            )
    assert calls == [True]
