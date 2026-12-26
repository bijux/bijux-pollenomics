"""Public-source grants bind actual captured observations to retained owners."""

import hashlib
import json
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.swedish_source_use import (
    neotoma_public as module,
)


def encode(value):
    return json.dumps(value, sort_keys=True).encode()


def dataset(identity, count):
    return {
        "datasetid": identity,
        "database": "European Pollen Database",
        "doi": ["10.21233/example"],
        "samples": [
            {
                "sampleid": identity * 10,
                "datum": [{"element": "pollen", "value": count}],
            }
        ],
    }


def site(value):
    return {"collectionunit": {"dataset": value}}


def test_public_policy_materializes_matching_source_and_refuses_changed_and_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    policy = b"synthetic published policy"
    monkeypatch.setattr(module, "_POLICY_SHA256", hashlib.sha256(policy).hexdigest())
    original = [dataset(1, 12), dataset(2, 19), dataset(3, 5)]
    part = encode({"rows": [{"site": site(value)} for value in original]})
    (tmp_path / "part-001.json").write_bytes(part)

    class Evidence:
        raw_root = tmp_path
        raw_files = (("part-001.json", hashlib.sha256(part).hexdigest()),)

        def assert_unchanged(self):
            assert (
                hashlib.sha256((tmp_path / "part-001.json").read_bytes()).hexdigest()
                == self.raw_files[0][1]
            )

        def manifest(self):
            return {"source_snapshot_id": "sha256:" + "a" * 64}

    public = {
        1: encode({"status": "success", "data": [{"site": site(dataset(1, 12))}]}),
        2: encode({"status": "success", "data": [{"site": site(dataset(2, 20))}]}),
    }
    entries = [
        {
            "dataset_id": i,
            "url": f"https://api.neotomadb.org/v2.0/data/downloads/{i}",
            "http_status": 200,
            "response_sha256": hashlib.sha256(body).hexdigest(),
        }
        for i, body in public.items()
    ]
    entries.append({"dataset_id": 3, "result": "unresolved"})
    receipt = encode(
        {"policy_sha256": hashlib.sha256(policy).hexdigest(), "results": entries}
    )
    results, refusals = module.materialize_public_observations(
        Evidence(),
        (1, 2, 3),
        policy_bytes=policy,
        capture_receipt_bytes=receipt,
        trusted_capture_sha256=hashlib.sha256(receipt).hexdigest(),
        public_responses=public,
    )
    assert results[1].value == {10: [{"element": "pollen", "value": 12}]}
    assert refusals == {
        2: "source_observations_changed",
        3: "source_or_public_capture_unavailable",
    }
    with pytest.raises(ValueError, match="trusted pin"):
        module.materialize_public_observations(
            Evidence(),
            (1,),
            policy_bytes=policy,
            capture_receipt_bytes=receipt,
            trusted_capture_sha256="0" * 64,
            public_responses=public,
        )
    with pytest.raises(ValueError, match="policy"):
        module.materialize_public_observations(
            Evidence(),
            (1,),
            policy_bytes=b"different",
            capture_receipt_bytes=receipt,
            trusted_capture_sha256=hashlib.sha256(receipt).hexdigest(),
            public_responses=public,
        )
