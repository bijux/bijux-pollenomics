"""Public-source grants bind actual captured observations to retained owners."""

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
from bijux_pollenomics_dev.source_completion.swedish_source_use import (
    neotoma_public as module,
)


def encode(value: object) -> bytes:
    return json.dumps(value, sort_keys=True).encode()


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -float("inf")])
def test_nonfinite_values_are_never_native_correspondence(value: float) -> None:
    assert not module._same_native_value(value, value)
    assert not module._same_native_value({"nested": [value]}, {"nested": [value]})


def dataset(identity: int | bool, count: Any) -> dict[str, Any]:
    return {
        "datasetid": identity,
        "database": "European Pollen Database",
        "doi": ["10.21233/example"],
        "samples": [
            {
                "sampleid": identity * 10,
                "datum": [{"element": "pollen", "value": count, "taxonid": 1}],
            }
        ],
    }


def site(value: Any) -> dict[str, Any]:
    return {"siteid": 1, "collectionunit": {"collectionunitid": 1, "dataset": value}}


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

        def assert_unchanged(self) -> None:
            assert (
                hashlib.sha256((tmp_path / "part-001.json").read_bytes()).hexdigest()
                == self.raw_files[0][1]
            )

        def manifest(self) -> dict[str, str]:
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
        cast(NeotomaEvidence, Evidence()),
        (1, 2, 3),
        policy_bytes=policy,
        capture_receipt_bytes=receipt,
        trusted_capture_sha256=hashlib.sha256(receipt).hexdigest(),
        public_responses=public,
    )
    assert results[1].value == {10: [{"element": "pollen", "value": 12, "taxonid": 1}]}
    assert refusals == {
        2: "source_observations_changed",
        3: "source_or_public_capture_unavailable",
    }
    balance, balance_refusals = module.materialize_public_observations(
        cast(NeotomaEvidence, Evidence()),
        (1,),
        policy_bytes=policy,
        capture_receipt_bytes=receipt,
        trusted_capture_sha256=hashlib.sha256(receipt).hexdigest(),
        public_responses=public,
        purpose="swedish-count-balance",
    )
    assert not balance_refusals
    assert {(a.request.data_class, a.request.use) for a in balance[1].authorities} == {
        ("counts", "analysis"),
        ("counts", "internal"),
        ("counts", "derivative"),
        ("exports", "internal"),
    }
    assert all(
        ("attribution", "required") in a.conditions for a in balance[1].authorities
    )
    source_for_balance = SourceIdentity(
        "neotoma:dataset:1", "a" * 64, hashlib.sha256(public[1]).hexdigest()
    )
    derivative_denial = DecisionRecord(
        "deny-derivative",
        UseRequest(source_for_balance, "counts", "derivative", "swedish-count-balance"),
        "deny",
        "preparer",
        "reviewer",
        "independent_reviewer",
        "review-evidence",
    )
    denied_balance, balance_reasons = module.materialize_public_observations(
        cast(NeotomaEvidence, Evidence()),
        (1,),
        policy_bytes=policy,
        capture_receipt_bytes=receipt,
        trusted_capture_sha256=hashlib.sha256(receipt).hexdigest(),
        public_responses=public,
        purpose="swedish-count-balance",
        reviewer_records=(derivative_denial,),
    )
    assert not denied_balance and balance_reasons == {
        1: "review_decision_or_condition_refused"
    }

    repeat, repeat_refusals = module.materialize_public_observations(
        cast(NeotomaEvidence, Evidence()),
        (1,),
        policy_bytes=policy,
        capture_receipt_bytes=receipt,
        trusted_capture_sha256=hashlib.sha256(receipt).hexdigest(),
        public_responses=public,
        purpose="swedish-repeat-dataset-review",
    )
    assert not repeat_refusals
    assert {a.request.purpose for a in repeat[1].authorities} == {
        "swedish-repeat-dataset-review"
    }
    assert {(a.request.data_class, a.request.use) for a in repeat[1].authorities} == {
        ("counts", "analysis"),
        ("counts", "internal"),
        ("counts", "derivative"),
        ("exports", "internal"),
    }

    local, local_refusals = module.materialize_public_observations(
        cast(NeotomaEvidence, Evidence()),
        (1,),
        policy_bytes=policy,
        capture_receipt_bytes=receipt,
        trusted_capture_sha256=hashlib.sha256(receipt).hexdigest(),
        public_responses=public,
        purpose="swedish-local-operator-comparison",
    )
    assert not local_refusals
    assert {a.request.purpose for a in local[1].authorities} == {
        "swedish-local-operator-comparison"
    }
    assert {(a.request.data_class, a.request.use) for a in local[1].authorities} == {
        ("counts", "analysis"),
        ("counts", "internal"),
        ("counts", "derivative"),
        ("exports", "internal"),
    }
    local_denial = DecisionRecord(
        "deny-local-derivative",
        UseRequest(
            source_for_balance,
            "counts",
            "derivative",
            "swedish-local-operator-comparison",
        ),
        "deny",
        "preparer",
        "reviewer",
        "independent_reviewer",
        "review-evidence",
    )
    denied_local, local_reasons = module.materialize_public_observations(
        cast(NeotomaEvidence, Evidence()),
        (1,),
        policy_bytes=policy,
        capture_receipt_bytes=receipt,
        trusted_capture_sha256=hashlib.sha256(receipt).hexdigest(),
        public_responses=public,
        purpose="swedish-local-operator-comparison",
        reviewer_records=(local_denial,),
    )
    assert not denied_local and local_reasons == {
        1: "review_decision_or_condition_refused"
    }

    joint, joint_refusals = module.materialize_public_observations(
        cast(NeotomaEvidence, Evidence()),
        (1,),
        policy_bytes=policy,
        capture_receipt_bytes=receipt,
        trusted_capture_sha256=hashlib.sha256(receipt).hexdigest(),
        public_responses=public,
        purpose="swedish-recent-age-cereal-review",
    )
    assert not joint_refusals
    assert {(a.request.data_class, a.request.use) for a in joint[1].authorities} == {
        ("counts", "analysis"),
        ("counts", "internal"),
        ("counts", "derivative"),
        ("exports", "internal"),
    }

    # A recomputed public capture must not turn a Boolean into native ID 1.
    mutated_dataset = dataset(1, 12)
    mutated_dataset["samples"][0]["datum"][0]["taxonid"] = True
    mutated_body = encode(
        {"status": "success", "data": [{"site": site(mutated_dataset)}]}
    )
    mutated_entries = [
        dict(entries[0], response_sha256=hashlib.sha256(mutated_body).hexdigest())
    ]
    mutated_receipt = encode(
        {
            "policy_sha256": hashlib.sha256(policy).hexdigest(),
            "results": mutated_entries,
        }
    )
    changed, refused = module.materialize_public_observations(
        cast(NeotomaEvidence, Evidence()),
        (1,),
        policy_bytes=policy,
        capture_receipt_bytes=mutated_receipt,
        trusted_capture_sha256=hashlib.sha256(mutated_receipt).hexdigest(),
        public_responses={1: mutated_body},
    )
    assert changed == {} and refused == {1: "source_observations_changed"}

    # An explicit reviewer refusal cannot be bypassed by a public licence.
    source = SourceIdentity(
        "neotoma:dataset:1", "a" * 64, hashlib.sha256(public[1]).hexdigest()
    )
    denial = DecisionRecord(
        "review-denial",
        UseRequest(source, "counts", "analysis", "swedish-observation-review"),
        "deny",
        "preparer",
        "reviewer",
        "independent_reviewer",
        "review-evidence",
    )
    denied, reasons = module.materialize_public_observations(
        cast(NeotomaEvidence, Evidence()),
        (1,),
        policy_bytes=policy,
        capture_receipt_bytes=receipt,
        trusted_capture_sha256=hashlib.sha256(receipt).hexdigest(),
        public_responses=public,
        reviewer_records=(denial,),
    )
    assert denied == {} and reasons == {1: "review_decision_or_condition_refused"}

    with pytest.raises(ValueError, match="trusted pin"):
        module.materialize_public_observations(
            cast(NeotomaEvidence, Evidence()),
            (1,),
            policy_bytes=policy,
            capture_receipt_bytes=receipt,
            trusted_capture_sha256="0" * 64,
            public_responses=public,
        )
    with pytest.raises(ValueError, match="policy"):
        module.materialize_public_observations(
            cast(NeotomaEvidence, Evidence()),
            (1,),
            policy_bytes=b"different",
            capture_receipt_bytes=receipt,
            trusted_capture_sha256=hashlib.sha256(receipt).hexdigest(),
            public_responses=public,
        )


@pytest.mark.parametrize("identity", [True, 1.0])
def test_noninteger_dataset_identity_is_not_an_integer_source(identity: object) -> None:
    item = dataset(1, 1)
    item["datasetid"] = identity
    payload = encode({"status": "success", "data": [{"site": site(item)}]})
    with pytest.raises(ValueError, match="identity"):
        module._dataset_response(payload, 1)
    with pytest.raises(ValueError, match="object"):
        module._dataset_response(b"[]", 1)


def test_exact_decimal_correspondence_preserves_numeric_value_without_boolean_aliasing() -> (
    None
):
    from decimal import Decimal

    assert module._same_native_value({"value": 1}, {"value": Decimal("1.000")})
    assert not module._same_native_value({"value": 1}, {"value": True})
    assert not module._same_native_value({"taxonid": 1}, {"taxonid": True})
