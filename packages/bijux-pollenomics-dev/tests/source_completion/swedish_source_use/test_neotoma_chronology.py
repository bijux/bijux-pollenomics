"""Licence chronology fields only when their selected native source agrees."""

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
from bijux_pollenomics_dev.source_completion.swedish_source_use import (
    neotoma_chronology as module,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use.neotoma_public import (
    _same_native_value,
)


def encode(value: object) -> bytes:
    return json.dumps(value, sort_keys=True).encode()


def site(value: Any = 12) -> dict[str, Any]:
    return {
        "siteid": 10,
        "geography": "excluded-coordinates",
        "collectionunit": {
            "collectionunitid": 20,
            "colldate": "1997",
            "chronologies": [{"chronologyid": 3, "control": value}],
            "dataset": {
                "datasetid": 1,
                "database": "European Pollen Database",
                "doi": ["10.21233/example"],
                "samples": [
                    {"sampleid": 30, "ages": [{"age": value}]},
                    {"sampleid": 31, "ages": [{"age": 100}]},
                ],
            },
        },
    }


def test_public_chronology_matches_only_selected_fields_and_obeys_denial(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    policy = b"synthetic public policy"
    monkeypatch.setattr(module, "_POLICY_SHA256", hashlib.sha256(policy).hexdigest())
    part = encode({"rows": [{"site": site()}]})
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

    public = encode({"status": "success", "data": [{"site": site(12.0)}]})

    def receipt(body: bytes) -> bytes:
        return encode(
            {
                "policy_sha256": hashlib.sha256(policy).hexdigest(),
                "results": [
                    {
                        "dataset_id": 1,
                        "url": "https://api.neotomadb.org/v2.0/data/downloads/1",
                        "http_status": 200,
                        "response_sha256": hashlib.sha256(body).hexdigest(),
                    }
                ],
            }
        )

    pin = receipt(public)
    args: dict[str, Any] = {
        "policy_bytes": policy,
        "capture_receipt_bytes": pin,
        "trusted_capture_sha256": hashlib.sha256(pin).hexdigest(),
        "public_responses": {1: public},
    }
    results, refusals = module.materialize_public_chronology(
        cast(NeotomaEvidence, Evidence()), {1: (30,)}, **args
    )
    assert not refusals and set(results[1].value["sample_ages"]) == {"30"}
    for value in (float("nan"), float("inf"), -float("inf")):
        invalid = encode({"status": "success", "data": [{"site": site(value)}]})
        invalid_pin = receipt(invalid)
        refused, reasons = module.materialize_public_chronology(
            cast(NeotomaEvidence, Evidence()),
            {1: (30,)},
            **{
                **args,
                "capture_receipt_bytes": invalid_pin,
                "trusted_capture_sha256": hashlib.sha256(invalid_pin).hexdigest(),
                "public_responses": {1: invalid},
            },
        )
        assert not refused and reasons == {1: "public_or_retained_source_invalid"}
    assert "excluded-coordinates" not in str(results[1].value)
    assert {(a.request.data_class, a.request.use) for a in results[1].authorities} == {
        (kind, use)
        for kind in ("chronology", "metadata")
        for use in ("analysis", "internal", "derivative")
    } | {("exports", "internal")}
    repeat, repeat_refusals = module.materialize_public_chronology(
        cast(NeotomaEvidence, Evidence()),
        {1: (30,)},
        **args,
        purpose="swedish-repeat-dataset-review",
    )
    assert not repeat_refusals
    assert {a.request.purpose for a in repeat[1].authorities} == {
        "swedish-repeat-dataset-review"
    }
    joint, joint_refusals = module.materialize_public_chronology(
        cast(NeotomaEvidence, Evidence()),
        {1: (30,)},
        **args,
        purpose="swedish-recent-age-cereal-review",
    )
    assert not joint_refusals
    assert {a.request.purpose for a in joint[1].authorities} == {
        "swedish-recent-age-cereal-review"
    }
    local, local_refusals = module.materialize_public_chronology(
        cast(NeotomaEvidence, Evidence()),
        {1: (30,)},
        **args,
        purpose="swedish-local-operator-comparison",
    )
    assert not local_refusals
    assert {a.request.purpose for a in local[1].authorities} == {
        "swedish-local-operator-comparison"
    }
    assert "excluded-coordinates" not in str(local[1].value)
    assert ("chronology", "derivative") in {
        (a.request.data_class, a.request.use) for a in joint[1].authorities
    }
    observed, observed_refusals = module.materialize_public_chronology(
        cast(NeotomaEvidence, Evidence()),
        {1: (30,)},
        **args,
        purpose="swedish-observed-site-profiles",
    )
    assert not observed_refusals
    assert {a.request.purpose for a in observed[1].authorities} == {
        "swedish-observed-site-profiles"
    }
    lineage, lineage_refusals = module.materialize_public_chronology(
        cast(NeotomaEvidence, Evidence()),
        {1: (30,)},
        **args,
        purpose="swedish-dating-control-lineage",
    )
    assert not lineage_refusals
    assert {a.request.purpose for a in lineage[1].authorities} == {
        "swedish-dating-control-lineage"
    }
    laboratory, laboratory_refusals = module.materialize_public_chronology(
        cast(NeotomaEvidence, Evidence()),
        {1: (30,)},
        **args,
        purpose="swedish-cereal-laboratory-review",
    )
    assert not laboratory_refusals
    assert {a.request.purpose for a in laboratory[1].authorities} == {
        "swedish-cereal-laboratory-review"
    }

    changed = site(True)
    changed_body = encode({"status": "success", "data": [{"site": changed}]})
    changed_pin = receipt(changed_body)
    refused, why = module.materialize_public_chronology(
        cast(NeotomaEvidence, Evidence()),
        {1: (30,)},
        **{
            **args,
            "capture_receipt_bytes": changed_pin,
            "trusted_capture_sha256": hashlib.sha256(changed_pin).hexdigest(),
            "public_responses": {1: changed_body},
        },
    )
    assert not refused and why == {1: "selected_chronology_or_owner_changed"}
    source = SourceIdentity(
        "neotoma:dataset:1", "a" * 64, hashlib.sha256(public).hexdigest()
    )
    deny = DecisionRecord(
        "deny-age",
        UseRequest(source, "chronology", "derivative", "swedish-chronology-review"),
        "deny",
        "preparer",
        "reviewer",
        "independent_reviewer",
        "review-evidence",
    )
    denied, why = module.materialize_public_chronology(
        cast(NeotomaEvidence, Evidence()), {1: (30,)}, **args, reviewer_records=(deny,)
    )
    assert not denied and why == {1: "review_decision_or_condition_refused"}
    laboratory_denial = DecisionRecord(
        "deny-laboratory-age",
        UseRequest(
            source, "chronology", "derivative", "swedish-cereal-laboratory-review"
        ),
        "deny",
        "preparer",
        "reviewer",
        "independent_reviewer",
        "review-evidence",
    )
    denied, why = module.materialize_public_chronology(
        cast(NeotomaEvidence, Evidence()),
        {1: (30,)},
        **args,
        purpose="swedish-cereal-laboratory-review",
        reviewer_records=(laboratory_denial,),
    )
    assert not denied and why == {1: "review_decision_or_condition_refused"}
    lineage_denial = DecisionRecord(
        "deny-lineage",
        UseRequest(
            source, "chronology", "derivative", "swedish-dating-control-lineage"
        ),
        "deny",
        "preparer",
        "reviewer",
        "independent_reviewer",
        "review-evidence",
    )
    denied, why = module.materialize_public_chronology(
        cast(NeotomaEvidence, Evidence()),
        {1: (30,)},
        **args,
        purpose="swedish-dating-control-lineage",
        reviewer_records=(lineage_denial,),
    )
    assert not denied and why == {1: "review_decision_or_condition_refused"}


def test_chronology_does_not_smuggle_nested_coordinates() -> None:
    source = site()
    source["collectionunit"]["chronologies"][0]["geography"] = {"coordinates": [20, 60]}
    with pytest.raises(ValueError, match="geographic coordinates"):
        module._fields(source, 1, (30,))


def test_omitted_age_array_is_distinct_from_explicit_null() -> None:
    first, second = site(), site()
    del first["collectionunit"]["dataset"]["samples"][0]["ages"]
    second["collectionunit"]["dataset"]["samples"][0]["ages"] = None
    assert not _same_native_value(
        module._fields(first, 1, (30,)), module._fields(second, 1, (30,))
    )


def test_selected_depth_and_analysis_unit_are_source_bound() -> None:
    first, second = site(), site()
    first["collectionunit"]["dataset"]["samples"][0].update(depth=2.5, analysisunitid=4)
    second["collectionunit"]["dataset"]["samples"][0].update(
        depth=2.5, analysisunitid=5
    )
    a = module._fields(first, 1, (30,))
    b = module._fields(second, 1, (30,))
    assert a["sample_support"]["30"]["depth"] == {"present": True, "value": 2.5}
    assert not _same_native_value(a, b)


@pytest.mark.parametrize(
    "purpose",
    [
        "swedish-repeat-dataset-review",
        "swedish-observed-site-profiles",
        "swedish-dating-control-lineage",
        "swedish-cereal-laboratory-review",
    ],
)
def test_historical_chronology_uses_exact_roster_and_respects_denial(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, purpose: str
) -> None:
    manifest_content = encode({"generated_on": "2025-01-01"})
    part = encode({"rows": [{"site": site()}]})
    (tmp_path / "manifest.json").write_bytes(manifest_content)
    (tmp_path / "part-001.json").write_bytes(part)
    for i in (0, 1):
        (tmp_path / f"datacite-1-{i}.json").write_bytes(b"reviewed metadata")
    monkeypatch.setattr(module, "REVIEWED_DATACITE", {1: ()})
    monkeypatch.setattr(
        module,
        "assess_historical_license",
        lambda *_args, **_kwargs: SimpleNamespace(evidence_sha256="b" * 64),
    )

    class Evidence:
        raw_root = tmp_path
        raw_files = (
            ("manifest.json", hashlib.sha256(manifest_content).hexdigest()),
            ("part-001.json", hashlib.sha256(part).hexdigest()),
        )

        def assert_unchanged(self) -> None:
            for name, digest in self.raw_files:
                assert (
                    hashlib.sha256((tmp_path / name).read_bytes()).hexdigest() == digest
                )

        def manifest(self) -> dict[str, str]:
            return {"source_snapshot_id": "sha256:" + "a" * 64}

    result, refused = module.materialize_historical_chronology(
        cast(NeotomaEvidence, Evidence()),
        {1: (30,)},
        historical_records=tmp_path,
        purpose=purpose,
    )
    assert not refused
    assert set(result[1].value["sample_ages"]) == {"30"}
    assert "excluded-coordinates" not in str(result[1].value)
    assert {a.request.purpose for a in result[1].authorities} == {purpose}
    source = SourceIdentity(
        "neotoma:dataset:1", "a" * 64, hashlib.sha256(part).hexdigest()
    )
    denial = DecisionRecord(
        "deny-age",
        UseRequest(source, "chronology", "derivative", purpose),
        "deny",
        "preparer",
        "reviewer",
        "independent_reviewer",
        "review-evidence",
    )
    denied, why = module.materialize_historical_chronology(
        cast(NeotomaEvidence, Evidence()),
        {1: (30,)},
        historical_records=tmp_path,
        purpose=purpose,
        reviewer_records=(denial,),
    )
    assert not denied and why == {1: "review_decision_or_condition_refused"}
    policy = b"synthetic policy"
    monkeypatch.setattr(module, "_POLICY_SHA256", hashlib.sha256(policy).hexdigest())
    receipt = encode(
        {
            "policy_sha256": hashlib.sha256(policy).hexdigest(),
            "results": [{"dataset_id": 1, "result": "unresolved"}],
        }
    )
    current_source = SourceIdentity("neotoma:dataset:1", "a" * 64, "c" * 64)
    current_denial = DecisionRecord(
        "deny-current-age",
        UseRequest(current_source, "chronology", "derivative", purpose),
        "deny",
        "preparer",
        "reviewer",
        "independent_reviewer",
        "review-evidence",
    )
    denied_fallback, fallback_reason = module.materialize_selected_chronology(
        cast(NeotomaEvidence, Evidence()),
        {1: (30,)},
        policy_bytes=policy,
        capture_receipt_bytes=receipt,
        trusted_capture_sha256=hashlib.sha256(receipt).hexdigest(),
        public_responses={},
        historical_records=tmp_path,
        purpose=purpose,
        reviewer_records=(current_denial,),
    )
    assert not denied_fallback and fallback_reason == {
        1: "review_decision_or_condition_refused"
    }
    _, missing = module.materialize_historical_chronology(
        cast(NeotomaEvidence, Evidence()),
        {2: (30,)},
        historical_records=tmp_path,
        purpose=purpose,
    )
    assert missing == {2: "historical_licence_or_source_unavailable"}
    _, missing_sample = module.materialize_historical_chronology(
        cast(NeotomaEvidence, Evidence()),
        {1: (999,)},
        historical_records=tmp_path,
        purpose=purpose,
    )
    assert missing_sample == {1: "historical_licence_or_source_invalid"}
    with pytest.raises(ValueError, match="purpose"):
        module.materialize_historical_chronology(
            cast(NeotomaEvidence, Evidence()),
            {1: (30,)},
            historical_records=tmp_path,
            purpose="public-export",
        )


def test_historical_fallback_never_evades_current_review_denial(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[dict[int, tuple[int, ...]]] = []
    monkeypatch.setattr(
        module,
        "materialize_public_chronology",
        lambda *_a, **_kw: (
            {},
            {
                1: "review_decision_or_condition_refused",
                2: "current_public_download_unavailable",
                3: "selected_chronology_or_owner_changed",
            },
        ),
    )

    def historical(
        _evidence: object, targets: dict[int, tuple[int, ...]], **_kwargs: Any
    ) -> tuple[dict[int, Any], dict[int, str]]:
        calls.append(targets)
        return {}, {2: "historical_licence_or_source_unavailable"}

    monkeypatch.setattr(module, "materialize_historical_chronology", historical)
    _, refusals = module.materialize_selected_chronology(
        cast(NeotomaEvidence, object()),
        {1: (10,), 2: (20,), 3: (30,)},
        policy_bytes=b"",
        capture_receipt_bytes=b"",
        trusted_capture_sha256="",
        public_responses={},
        historical_records=tmp_path,
        purpose="swedish-chronology-review",
    )
    assert calls == [{2: (20,)}]
    assert refusals == {
        1: "review_decision_or_condition_refused",
        2: "historical_licence_or_source_unavailable",
        3: "selected_chronology_or_owner_changed",
    }


def test_cereal_reporting_window_purpose_is_separate_and_dataset_scoped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics_dev.source_completion.swedish_source_use.purposes import (
        CEREAL_OBSERVABILITY,
        CEREAL_REPORTING_WINDOWS,
        CURRENT_CHRONOLOGY_PURPOSES,
        PRIVATE_COUNT_PURPOSES,
    )

    policy = b"synthetic reviewed source-window licence"
    monkeypatch.setattr(module, "_POLICY_SHA256", hashlib.sha256(policy).hexdigest())
    native = site()
    native["collectionunit"]["dataset"]["datasetid"] = 19913
    part = encode({"rows": [{"site": native}]})
    (tmp_path / "part-001.json").write_bytes(part)

    class Evidence:
        raw_root = tmp_path
        raw_files = (("part-001.json", hashlib.sha256(part).hexdigest()),)

        def assert_unchanged(self) -> None:
            assert (tmp_path / "part-001.json").read_bytes() == part

        def manifest(self) -> dict[str, str]:
            return {"source_snapshot_id": "sha256:" + "a" * 64}

    evidence = cast(NeotomaEvidence, Evidence())
    public = encode({"status": "success", "data": [{"site": native}]})
    receipt = encode(
        {
            "policy_sha256": hashlib.sha256(policy).hexdigest(),
            "results": [
                {
                    "dataset_id": 19913,
                    "url": "https://api.neotomadb.org/v2.0/data/downloads/19913",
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
        "public_responses": {19913: public},
        "purpose": CEREAL_REPORTING_WINDOWS,
    }
    results, refusals = module.materialize_public_chronology(
        evidence, {19913: (30, 31)}, **args
    )
    assert not refusals and set(results) == {19913}
    assert set(results[19913].value["sample_ages"]) == {"30", "31"}
    assert "geography" not in str(results[19913].value)
    assert CEREAL_REPORTING_WINDOWS not in PRIVATE_COUNT_PURPOSES
    assert CEREAL_OBSERVABILITY not in CURRENT_CHRONOLOGY_PURPOSES
    assert {a.request.purpose for a in results[19913].authorities} == {
        CEREAL_REPORTING_WINDOWS
    }
    for targets in ({1: (30,)}, {19913: (30,), 1: (31,)}):
        with pytest.raises(ValueError, match="confined"):
            module.materialize_public_chronology(evidence, targets, **args)
    for kind in ("chronology", "metadata"):
        source = SourceIdentity(
            "neotoma:dataset:19913", "a" * 64, hashlib.sha256(public).hexdigest()
        )
        denied = DecisionRecord(
            "deny-" + kind,
            UseRequest(source, kind, "derivative", CEREAL_REPORTING_WINDOWS),
            "deny",
            "preparer",
            "reviewer",
            "independent_reviewer",
            "source-evidence",
        )
        refused, reasons = module.materialize_public_chronology(
            evidence, {19913: (30, 31)}, **args, reviewer_records=(denied,)
        )
        assert not refused and reasons == {
            19913: "review_decision_or_condition_refused"
        }
    with pytest.raises(ValueError, match="Historical chronology purpose"):
        module.materialize_historical_chronology(
            evidence,
            {19913: (30,)},
            historical_records=tmp_path,
            purpose=CEREAL_REPORTING_WINDOWS,
        )
