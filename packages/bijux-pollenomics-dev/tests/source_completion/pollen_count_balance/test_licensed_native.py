"""Historical licence coverage does not assert current API or acquisition authenticity."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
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
    CountAccess,
    capture_access,
)
from bijux_pollenomics_dev.source_completion.pollen_count_balance.licensed_native import (
    count_metadata,
    materialize_count_details,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use import (
    historical_neotoma,
    neotoma_public,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use.neotoma_json import (
    native_json_text,
)


def fixture(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    purpose: str = "swedish-count-balance",
    retained_depth: object = 2.125,
    public_depth: object = None,
    retained_geometry: object = None,
    public_geometry: object = None,
    public_note: object = "Original sum not reported",
) -> tuple[NeotomaEvidence, CountAccess, bytes]:
    def encode(value: Any) -> bytes:
        return json.dumps(value, sort_keys=True).encode()

    def site(identity: int, *, public: bool = False) -> dict[str, Any]:
        return {
            "siteid": identity,
            "geography": public_geometry
            if public and public_geometry is not None
            else retained_geometry
            if retained_geometry is not None
            else {"coordinates": [60, 10]},
            "collectionunit": {
                "collectionunitid": identity,
                "chronologies": [{"unsupported": "not returned"}],
                "dataset": {
                    "datasetid": identity,
                    "database": "European Pollen Database",
                    "doi": [f"10.21233/{identity}-old", f"10.21233/{identity}-current"],
                    "datasetnotes": public_note
                    if public
                    else "Original sum not reported",
                    "datasetpi": [
                        {"contactname": "Named source author", "email": "excluded"}
                    ],
                    "samples": [
                        {
                            "sampleid": identity * 10,
                            "depth": public_depth
                            if public and public_depth is not None
                            else retained_depth,
                            "ages": [100],
                            "datum": [{"value": 2.125, "units": "NISP"}],
                        }
                    ],
                },
            },
        }

    policy = b"synthetic reviewed CC BY policy"
    monkeypatch.setattr(neotoma_public, "_POLICY_SHA256", sha256(policy).hexdigest())
    monkeypatch.setattr(
        "bijux_pollenomics_dev.source_completion.pollen_count_balance.licensed_native._POLICY_SHA256",
        sha256(policy).hexdigest(),
    )
    (tmp_path / "policy.html").write_bytes(policy)
    part = encode({"rows": [{"site": site(i)} for i in (1, 2)]})
    (tmp_path / "part-001.json").write_bytes(part)
    (tmp_path / "manifest.json").write_bytes(encode({"generated_on": "2026-04-01"}))

    class Evidence:
        raw_root = tmp_path
        raw_files = (("part-001.json", sha256(part).hexdigest()),)

        def manifest(self) -> dict[str, str]:
            return {"source_snapshot_id": "sha256:" + "a" * 64}

        def assert_unchanged(self) -> None:
            assert (self.raw_root / "part-001.json").read_bytes() == part

    public = {
        1: encode({"status": "success", "data": [{"site": site(1, public=True)}]}),
        2: encode({"status": "success", "data": []}),
    }
    for identity, raw in public.items():
        (tmp_path / f"{identity}.json").write_bytes(raw)
    receipt = encode(
        {
            "policy_sha256": sha256(policy).hexdigest(),
            "results": [
                {
                    "dataset_id": 1,
                    "url": "https://api.neotomadb.org/v2.0/data/downloads/1",
                    "http_status": 200,
                    "response_sha256": sha256(public[1]).hexdigest(),
                },
                {"dataset_id": 2, "result": "unresolved"},
            ],
        }
    )
    (tmp_path / "capture.json").write_bytes(receipt)
    reviewed = []
    for index, suffix in enumerate(("old", "current")):
        doi = f"10.21233/2-{suffix}"
        attributes = {
            "doi": doi,
            "url": "http://data.neotomadb.org/2"
            if index == 0
            else "https://data.neotomadb.org/datasets/2",
            "version": "1.0",
            "created": "2022-01-01T00:00:00Z",
            "registered": "2022-01-02T00:00:00Z",
            "updated": "2025-01-01T00:00:00Z",
            "creators": [{"name": "Named source author"}],
            "rightsList": [
                {
                    "rights": "CC-BY4",
                    "rightsUri": "http://creativecommons.org/licenses/by/4.0/deed.en_US",
                }
            ],
        }
        raw = encode({"data": {"attributes": attributes}})
        (tmp_path / f"datacite-2-{index}.json").write_bytes(raw)
        reviewed.append((doi, sha256(raw).hexdigest()))
    monkeypatch.setitem(historical_neotoma.REVIEWED_DATACITE, 2, tuple(reviewed))
    evidence = cast(NeotomaEvidence, Evidence())
    access = capture_access(
        evidence,
        (1, 2),
        policy=tmp_path / "policy.html",
        capture_receipt=tmp_path / "capture.json",
        trusted_capture_sha256=sha256(receipt).hexdigest(),
        public_responses=tmp_path,
        purpose=purpose,
    )
    return evidence, access, part


def _recapture_second_source(
    tmp_path: Path,
    evidence: NeotomaEvidence,
    part: bytes,
    *,
    variant: str,
    reviewer_records: tuple[DecisionRecord, ...] = (),
) -> CountAccess:
    """Exercise current correspondence before historical source assessment."""
    site = json.loads(part)["rows"][1]["site"]
    if variant == "changed":
        site["collectionunit"]["dataset"]["samples"][0]["datum"][0]["value"] = 99
    elif variant == "dataset_identity":
        site["collectionunit"]["dataset"]["datasetid"] = 999
    elif variant == "site_owner":
        site["siteid"] = 999
    elif variant == "unit_owner":
        site["collectionunit"]["collectionunitid"] = 999
    current = json.dumps(
        {"status": "success", "data": [{"site": site}]}, sort_keys=True
    ).encode()
    if variant == "malformed":
        current = b"[]"
    (tmp_path / "2.json").write_bytes(current)
    receipt = json.loads((tmp_path / "capture.json").read_bytes())
    receipt["results"][1] = {
        "dataset_id": 2,
        "url": "https://api.neotomadb.org/v2.0/data/downloads/999"
        if variant == "identity"
        else "https://api.neotomadb.org/v2.0/data/downloads/2",
        "http_status": 200,
        "response_sha256": sha256(current).hexdigest(),
    }
    encoded = json.dumps(receipt, sort_keys=True).encode()
    (tmp_path / "capture.json").write_bytes(encoded)
    return capture_access(
        evidence,
        (1, 2),
        policy=tmp_path / "policy.html",
        capture_receipt=tmp_path / "capture.json",
        trusted_capture_sha256=sha256(encoded).hexdigest(),
        public_responses=tmp_path,
        reviewer_records=reviewer_records,
        verify_reviewer=lambda _: True,
    )


@pytest.mark.parametrize(
    ("variant", "expected", "category"),
    [
        ("changed", "source_observations_changed", "source_content_differs"),
        ("identity", "public_capture_identity_differs", "capture_identity_mismatch"),
        (
            "dataset_identity",
            "public_dataset_identity_differs",
            "native_identity_mismatch",
        ),
        ("site_owner", "public_native_owner_differs", "native_owner_mismatch"),
        ("unit_owner", "public_native_owner_differs", "native_owner_mismatch"),
        ("malformed", "public_or_retained_source_invalid", "malformed_source_evidence"),
    ],
)
def test_historical_counts_keep_distinct_current_refusals(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    variant: str,
    expected: str,
    category: str,
) -> None:
    evidence, _access, part = fixture(tmp_path, monkeypatch)
    current = _recapture_second_source(tmp_path, evidence, part, variant=variant)
    assert current.refusals[2] == expected
    result = materialize_count_details(evidence, current, historical_records=tmp_path)
    assert result.qualifications[2]["current_public_status"] == expected
    assert result.qualifications[2]["current_public_refusal_category"] == category
    assert (
        result.qualifications[2]["license_basis"]
        == "reviewed_dated_historical_doi_licence"
    )
    assert result.permitted[2].plan.sources[0] == SourceIdentity(
        "neotoma:dataset:2", "a" * 64, sha256(part).hexdigest()
    )
    assert result.metadata[2].value["site_id"] == 2
    assert result.metadata[2].value["collection_unit_id"] == 2
    qualification = result.qualifications[2]
    assert qualification["retained_source_snapshot"] == "sha256:" + "a" * 64
    assert qualification["retained_source_part_sha256"] == sha256(part).hexdigest()
    assert qualification["retained_native_owner"] == {
        "site_id": 2,
        "collection_unit_id": 2,
        "dataset_id": 2,
    }
    assert (
        qualification["current_response_sha256"]
        == sha256((tmp_path / "2.json").read_bytes()).hexdigest()
    )
    assert qualification["current_capture_sha256"] == current.capture_sha256
    assert result.permitted[2].value == {
        20: [{"value": Decimal("2.125"), "units": "NISP"}]
    }


def test_actual_current_denial_is_not_bypassed_by_historical_license(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    evidence, _access, part = fixture(tmp_path, monkeypatch)
    current = _recapture_second_source(tmp_path, evidence, part, variant="matching")
    current_raw = (tmp_path / "2.json").read_bytes()
    source = SourceIdentity(
        "neotoma:dataset:2", "a" * 64, sha256(current_raw).hexdigest()
    )
    denial = DecisionRecord(
        "controlled-current-denial",
        UseRequest(source, "counts", "derivative", current.purpose),
        "deny",
        "preparer",
        "reviewer",
        "independent_reviewer",
        "controlled reviewer evidence",
    )
    current = _recapture_second_source(
        tmp_path, evidence, part, variant="matching", reviewer_records=(denial,)
    )
    assert current.refusals[2] == "review_decision_or_condition_refused"
    result = materialize_count_details(
        evidence,
        current,
        historical_records=tmp_path,
        reviewer_records=(denial,),
        verify_reviewer=lambda _: True,
    )
    assert 2 not in result.permitted and 2 not in result.metadata
    assert result.refusals[2] == "review_decision_or_condition_refused"
    assert (
        result.qualifications[2]["current_public_status"]
        == "review_decision_or_condition_refused"
    )
    assert result.qualifications[2]["license_basis"] == "unresolved"
    assert (
        result.qualifications[2]["current_public_refusal_category"]
        == "use_denied_or_unverified"
    )


def test_captured_denial_survives_owner_mismatch_and_later_omission(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    evidence, _, part = fixture(tmp_path, monkeypatch)
    current = _recapture_second_source(tmp_path, evidence, part, variant="site_owner")
    identity = SourceIdentity(
        "neotoma:dataset:2",
        "a" * 64,
        sha256((tmp_path / "2.json").read_bytes()).hexdigest(),
    )
    denial = DecisionRecord(
        "captured-denial",
        UseRequest(identity, "counts", "derivative", current.purpose),
        "deny",
        "preparer",
        "reviewer",
        "independent_reviewer",
        "controlled evidence",
    )
    current = _recapture_second_source(
        tmp_path, evidence, part, variant="site_owner", reviewer_records=(denial,)
    )
    assert current.refusals[2] == "public_native_owner_differs"
    result = materialize_count_details(evidence, current, historical_records=tmp_path)
    assert 2 not in result.permitted
    assert result.refusals[2] == "review_decision_or_condition_refused"


def test_captured_reviewer_inputs_are_detached_and_cannot_be_replaced(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    evidence, _, part = fixture(tmp_path, monkeypatch)
    first = _recapture_second_source(tmp_path, evidence, part, variant="unit_owner")
    identity = SourceIdentity(
        "neotoma:dataset:2",
        "a" * 64,
        sha256((tmp_path / "2.json").read_bytes()).hexdigest(),
    )
    denial = DecisionRecord(
        "captured-denial",
        UseRequest(identity, "counts", "derivative", first.purpose),
        "deny",
        "preparer",
        "reviewer",
        "independent_reviewer",
        "controlled evidence",
    )
    records = [denial]
    context = {"review_scope": "retained"}
    current = capture_access(
        evidence,
        (1, 2),
        policy=tmp_path / "policy.html",
        capture_receipt=tmp_path / "capture.json",
        trusted_capture_sha256=first.capture_sha256,
        public_responses=tmp_path,
        reviewer_records=records,
        reviewer_context=context,
        verify_reviewer=lambda _: True,
    )
    records.clear()
    context["review_scope"] = "changed"
    with pytest.raises(ValueError, match="reviewer context changed"):
        materialize_count_details(
            evidence, current, historical_records=tmp_path, reviewer_context=context
        )
    result = materialize_count_details(
        evidence, current, historical_records=tmp_path, verify_reviewer=lambda _: False
    )
    assert 2 not in result.permitted
    assert result.refusals[2] == "review_decision_or_condition_refused"


def test_unrecognized_current_refusal_does_not_trigger_historical_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    evidence, access, _part = fixture(tmp_path, monkeypatch)
    access = replace(access, refusals={2: "unrecognized_source_use_refusal"})
    result = materialize_count_details(evidence, access, historical_records=tmp_path)
    assert 2 not in result.permitted and 2 not in result.metadata
    assert result.refusals[2] == "unrecognized_source_use_refusal"
    assert (
        result.qualifications[2]["current_public_refusal_category"]
        == "unrecognized_refusal"
    )


@pytest.mark.parametrize("owner", [True, 2.0, None])
@pytest.mark.parametrize("owner_kind", ["site", "collection_unit"])
def test_invalid_historical_native_owner_refuses_before_count_materialization(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, owner: object, owner_kind: str
) -> None:
    from bijux_pollenomics_dev.source_completion.pollen_count_balance import (
        licensed_native,
    )

    _evidence, access, part = fixture(tmp_path, monkeypatch)
    body = json.loads(part)
    site = body["rows"][1]["site"]
    if owner_kind == "site":
        site["siteid"] = owner
    else:
        site["collectionunit"]["collectionunitid"] = owner
    changed = json.dumps(body, sort_keys=True).encode()
    (tmp_path / "part-001.json").write_bytes(changed)

    class Evidence:
        raw_root = tmp_path
        raw_files = (("part-001.json", sha256(changed).hexdigest()),)

        def manifest(self) -> dict[str, str]:
            return {"source_snapshot_id": "sha256:" + "a" * 64}

        def assert_unchanged(self) -> None:
            assert (self.raw_root / "part-001.json").read_bytes() == changed

    original = licensed_native._materialize
    attempted: list[tuple[int, str]] = []

    def observe(*args: Any, **kwargs: Any) -> Any:
        attempted.append((args[2], kwargs["data_class"]))
        return original(*args, **kwargs)

    monkeypatch.setattr(licensed_native, "_materialize", observe)
    with pytest.raises(ValueError, match="owner"):
        materialize_count_details(
            cast(NeotomaEvidence, Evidence()), access, historical_records=tmp_path
        )
    assert (2, "counts") not in attempted


@pytest.mark.parametrize("verified", [False, True])
def test_controlled_historical_reviewer_authority_is_verified(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, verified: bool
) -> None:
    evidence, access, part = fixture(tmp_path, monkeypatch)
    source = SourceIdentity("neotoma:dataset:2", "a" * 64, sha256(part).hexdigest())
    allow = DecisionRecord(
        "controlled-historical-allow",
        UseRequest(source, "counts", "derivative", access.purpose),
        "allow",
        "preparer",
        "reviewer",
        "independent_reviewer",
        "controlled reviewer evidence",
    )
    result = materialize_count_details(
        evidence,
        access,
        historical_records=tmp_path,
        reviewer_records=(allow,),
        verify_reviewer=lambda record: verified and record == allow,
    )
    if verified:
        assert 2 in result.permitted
        assert allow in result.permitted[2].authorities
    else:
        assert 2 not in result.permitted
        assert result.refusals[2] == "review_decision_or_condition_refused"


def test_equivalent_native_depth_tokens_keep_public_metadata(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    evidence, access, part = fixture(
        tmp_path, monkeypatch, retained_depth=10, public_depth=10.0
    )
    public = (tmp_path / "1.json").read_bytes()
    result = materialize_count_details(evidence, access, historical_records=tmp_path)
    assert result.metadata[1].value["samples"]["10"]["depth"] == {
        "present": True,
        "value": Decimal("10.0"),
    }
    assert (tmp_path / "part-001.json").read_bytes() == part
    assert (tmp_path / "1.json").read_bytes() == public
    assert (
        result.metadata[1].plan.sources[0].evidence_sha256 == sha256(public).hexdigest()
    )


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -float("inf")])
def test_nonfinite_public_metadata_cannot_obtain_a_source_grant(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, value: float
) -> None:
    _evidence, access, _part = fixture(tmp_path, monkeypatch, public_depth=value)
    assert 1 not in access.permitted
    assert access.refusals[1] == "public_or_retained_source_invalid"


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -float("inf")])
def test_nonfinite_retained_metadata_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, value: float
) -> None:
    with pytest.raises(ValueError, match="nonfinite|non-finite"):
        fixture(tmp_path, monkeypatch, retained_depth=value)


@pytest.mark.parametrize("string_geometry", [False, True])
def test_exact_public_geography_keeps_authorized_latitude_support(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, string_geometry: bool
) -> None:
    geometry: Any = {
        "type": "Point",
        "crs": {"properties": {"name": "EPSG:4326"}},
        "coordinates": [10, 60],
    }
    current: Any = {**geometry, "coordinates": [10.0, 60.0]}
    if string_geometry:
        geometry = current = json.dumps(current)
    evidence, access, part = fixture(
        tmp_path,
        monkeypatch,
        purpose="swedish-observed-site-profiles",
        retained_geometry=geometry,
        public_geometry=current,
    )
    result = materialize_count_details(evidence, access, historical_records=tmp_path)
    assert result.qualifications[1]["latitude_band"] == {
        "band": "[58,61) degrees north",
        "reason": "whole_source_geometry",
    }
    assert result.metadata[1].value["samples"]["10"]["depth"]["value"] == Decimal(
        "2.125"
    )
    assert (tmp_path / "part-001.json").read_bytes() == part
    assert "geography" not in native_json_text(result.metadata[1].value)


@pytest.mark.parametrize(
    "purpose",
    [
        "swedish-count-balance",
        "swedish-repeat-dataset-review",
        "swedish-counting-protocol-review",
        "swedish-cereal-laboratory-review",
        "swedish-cereal-observability-review",
    ],
)
def test_historical_licence_returns_scoped_counts_and_whitelisted_metadata(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, purpose: str
) -> None:
    evidence, access, _part = fixture(tmp_path, monkeypatch, purpose=purpose)
    assert set(access.permitted) == {1}
    result = materialize_count_details(evidence, access, historical_records=tmp_path)
    assert set(result.permitted) == {1, 2} and not result.refusals
    assert result.permitted[2].value == {20: [{"value": 2.125, "units": "NISP"}]}
    assert isinstance(result.permitted[2].value[20][0]["value"], Decimal)
    assert set(result.metadata) == {1, 2}
    metadata = result.metadata[2].value
    assert metadata["samples"]["20"]["depth"] == {"present": True, "value": 2.125}
    assert metadata["samples"]["20"]["thickness"] == {"present": False, "value": None}
    encoded = native_json_text(metadata)
    assert (
        "coordinates" not in encoded
        and "ages" not in encoded
        and "chronologies" not in encoded
        and "email" not in encoded
    )
    assert (
        result.qualifications[2]["current_public_status"]
        == "current_public_download_unavailable"
    )
    assert (
        result.qualifications[2]["current_public_refusal_category"]
        == "capture_unavailable"
    )
    assert result.qualifications[2]["original_http_acquisition"] == "not_authenticated"
    assert (
        result.qualifications[2]["retained_payload_version"] == "not_provided_by_source"
    )
    assert (
        result.qualifications[2]["license_basis"]
        == "reviewed_dated_historical_doi_licence"
    )
    assert {
        (a.request.data_class, a.request.use) for a in result.permitted[2].authorities
    } == {
        ("counts", "analysis"),
        ("counts", "internal"),
        ("counts", "derivative"),
        ("exports", "internal"),
    }
    assert all(a.request.purpose == purpose for a in result.permitted[2].authorities)


@pytest.mark.parametrize(
    "purpose",
    [
        "swedish-count-balance",
        "swedish-counting-protocol-review",
        "swedish-cereal-laboratory-review",
        "swedish-cereal-observability-review",
    ],
)
def test_historical_reviewer_denial_precedes_count_extraction(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, purpose: str
) -> None:
    evidence, access, part = fixture(tmp_path, monkeypatch, purpose=purpose)
    source = SourceIdentity("neotoma:dataset:2", "a" * 64, sha256(part).hexdigest())
    denial = DecisionRecord(
        "deny-old-counts",
        UseRequest(source, "counts", "derivative", purpose),
        "deny",
        "preparer",
        "reviewer",
        "independent_reviewer",
        "evidence",
    )
    result = materialize_count_details(
        evidence, access, historical_records=tmp_path, reviewer_records=(denial,)
    )
    assert 2 not in result.permitted and 2 not in result.metadata
    assert result.refusals[2] == "review_decision_or_condition_refused"


def test_changed_historical_record_stays_blocked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    evidence, access, _part = fixture(tmp_path, monkeypatch)
    (tmp_path / "datacite-2-0.json").write_bytes(b"changed")
    result = materialize_count_details(evidence, access, historical_records=tmp_path)
    assert set(result.permitted) == {1}
    assert (
        result.qualifications[2]["metadata_status"] == "historical_license_unresolved"
    )


def test_whitelist_preserves_missing_null_and_exact_owner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _evidence, _access, part = fixture(tmp_path, monkeypatch)
    site = json.loads(part)["rows"][0]["site"]
    site["collectionunit"]["dataset"]["samples"][0]["thickness"] = None
    assert count_metadata(site, 1)["samples"]["10"]["thickness"] == {
        "present": True,
        "value": None,
    }
    with pytest.raises(ValueError, match="owner differs"):
        count_metadata(site, 2)


@pytest.mark.parametrize(
    "purpose",
    [
        "swedish-count-balance",
        "swedish-observed-site-profiles",
        "swedish-cereal-laboratory-review",
        "swedish-cereal-observability-review",
    ],
)
@pytest.mark.parametrize("use", ["analysis", "derivative"])
def test_new_current_count_denial_replaces_cached_allowance(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, use: str, purpose: str
) -> None:
    evidence, access, _part = fixture(tmp_path, monkeypatch, purpose=purpose)
    raw = (tmp_path / "1.json").read_bytes()
    identity = SourceIdentity("neotoma:dataset:1", "a" * 64, sha256(raw).hexdigest())
    denied = DecisionRecord(
        "deny-current",
        UseRequest(identity, "counts", use, purpose),
        "deny",
        "preparer",
        "reviewer",
        "independent_reviewer",
        "evidence",
    )
    assert 1 in access.permitted
    result = materialize_count_details(
        evidence, access, historical_records=tmp_path, reviewer_records=(denied,)
    )
    assert 1 not in result.permitted and 1 not in result.metadata
    assert result.refusals[1] == "review_decision_or_condition_refused"


def test_historical_route_never_overrides_an_existing_decision_refusal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    evidence, access, _part = fixture(tmp_path, monkeypatch)
    denied = replace(access, refusals={2: "review_decision_or_condition_refused"})
    result = materialize_count_details(evidence, denied, historical_records=tmp_path)
    assert 2 not in result.permitted and 2 not in result.metadata
    assert result.refusals[2] == "review_decision_or_condition_refused"


@pytest.mark.parametrize(
    "purpose",
    [
        "swedish-count-balance",
        "swedish-cereal-laboratory-review",
        "swedish-cereal-observability-review",
    ],
)
def test_metadata_denial_preserves_independently_permitted_observed_counts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, purpose: str
) -> None:
    evidence, access, _part = fixture(tmp_path, monkeypatch, purpose=purpose)
    identity = SourceIdentity(
        "neotoma:dataset:1",
        "a" * 64,
        sha256((tmp_path / "1.json").read_bytes()).hexdigest(),
    )
    denied = DecisionRecord(
        "deny-method-fields",
        UseRequest(identity, "metadata", "analysis", purpose),
        "deny",
        "preparer",
        "reviewer",
        "independent_reviewer",
        "evidence",
    )
    result = materialize_count_details(
        evidence, access, historical_records=tmp_path, reviewer_records=(denied,)
    )
    assert set(result.permitted) == {1, 2}
    assert 1 not in result.metadata
    assert (
        result.qualifications[1]["metadata_status"]
        == "review_decision_or_condition_refused"
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("version", "2.0"),
        ("url", "http://data.neotomadb.org/3"),
        ("updated", "2027-01-01T00:00:00Z"),
        ("rightsList", []),
    ],
)
def test_even_reviewed_bytes_need_native_version_date_and_licence_correspondence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, field: str, value: object
) -> None:
    fixture(tmp_path, monkeypatch)
    path = tmp_path / "datacite-2-0.json"
    body = json.loads(path.read_bytes())
    body["data"]["attributes"][field] = value
    changed = json.dumps(body).encode()
    old = historical_neotoma.REVIEWED_DATACITE[2]
    monkeypatch.setitem(
        historical_neotoma.REVIEWED_DATACITE,
        2,
        ((old[0][0], sha256(changed).hexdigest()), old[1]),
    )
    with pytest.raises(ValueError, match="owner, version, date or licence"):
        historical_neotoma.assess_historical_license(
            2,
            ["10.21233/2-old", "10.21233/2-current"],
            (changed, (tmp_path / "datacite-2-1.json").read_bytes()),
            declared_source_date="2026-04-01",
        )


@pytest.mark.parametrize(
    "field", ["depthunits", "depthunit", "depth_unit", "depth_units"]
)
def test_source_metadata_preserves_each_depth_unit_alias(field: str) -> None:
    site = {
        "siteid": 1,
        "collectionunit": {
            "collectionunitid": 2,
            "dataset": {
                "datasetid": 3,
                "samples": [{"sampleid": 4, "datum": [], field: "mm"}],
            },
        },
    }
    projected = count_metadata(site, 3)
    assert projected["samples"]["4"][field] == {"present": True, "value": "mm"}


def test_profile_purpose_separately_authorizes_coarse_geography(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    evidence, access, _part = fixture(
        tmp_path, monkeypatch, purpose="swedish-observed-site-profiles"
    )
    result = materialize_count_details(evidence, access, historical_records=tmp_path)
    assert set(result.permitted) == {1, 2}
    assert result.metadata[1].value["samples"]["10"]["depthunit"] == {
        "present": False,
        "value": None,
    }
    assert result.metadata[1].value["samples"]["10"]["source_sample_ordinal"] == 0
    authorities = result.qualifications[1]["coordinate_authorities"]
    assert {
        (item["request"]["data_class"], item["request"]["use"]) for item in authorities
    } == {
        ("coordinates", "analysis"),
        ("coordinates", "internal"),
        ("coordinates", "derivative"),
        ("exports", "internal"),
    }
    assert result.qualifications[1]["latitude_band"]["band"] == "unresolved"
    assert "geography" not in native_json_text(result.metadata[1].value)


def test_coordinate_denial_does_not_suppress_depth_counts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    evidence, access, _part = fixture(
        tmp_path, monkeypatch, purpose="swedish-observed-site-profiles"
    )
    identity = SourceIdentity(
        "neotoma:dataset:1",
        "a" * 64,
        sha256((tmp_path / "1.json").read_bytes()).hexdigest(),
    )
    denial = DecisionRecord(
        "deny-coordinate-use",
        UseRequest(identity, "coordinates", "analysis", access.purpose),
        "deny",
        "preparer",
        "reviewer",
        "independent_reviewer",
        "evidence",
    )
    result = materialize_count_details(
        evidence, access, historical_records=tmp_path, reviewer_records=(denial,)
    )
    assert 1 in result.permitted and 1 in result.metadata
    assert result.qualifications[1]["latitude_band"] == {
        "band": "unresolved",
        "reason": "coordinate_use_refused",
    }
    assert "coordinate_authorities" not in result.qualifications[1]


def test_site_name_is_explicit_opt_in_and_typed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    evidence, access, part = fixture(tmp_path, monkeypatch)
    site = json.loads(part)["rows"][0]["site"]
    site["sitename"] = "Named lake"
    assert "site_name" not in count_metadata(site, 1)
    assert count_metadata(site, 1, include_site_name=True)["site_name"] == {
        "present": True,
        "value": "Named lake",
    }
    site["sitename"] = 4
    with pytest.raises(ValueError, match="site name"):
        count_metadata(site, 1, include_site_name=True)
    result = materialize_count_details(
        evidence, access, historical_records=tmp_path, include_site_name=True
    )
    assert result.metadata[1].value["site_name"] == {"present": False, "value": None}


def test_opted_in_name_difference_refuses_current_metadata(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    evidence, access, _part = fixture(tmp_path, monkeypatch)
    path = tmp_path / "1.json"
    response = json.loads(path.read_bytes())
    response["data"][0]["site"]["sitename"] = "Different name"
    changed = json.dumps(response, sort_keys=True).encode()
    path.write_bytes(changed)
    access = replace(
        access,
        files=tuple((p, changed if p == path else raw) for p, raw in access.files),
    )
    result = materialize_count_details(
        evidence, access, historical_records=tmp_path, include_site_name=True
    )
    assert 1 in result.permitted
    assert 1 not in result.metadata
    assert result.qualifications[1]["metadata_status"] == "current_metadata_differs"


@pytest.mark.parametrize("invalid_note", [False, True])
@pytest.mark.parametrize("deny_coordinates", [False, True])
def test_metadata_failure_keeps_independent_coordinate_assessment(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    invalid_note: bool,
    deny_coordinates: bool,
) -> None:
    geometry = {
        "type": "Point",
        "crs": {"properties": {"name": "EPSG:4326"}},
        "coordinates": [10, 60],
    }
    evidence, access, part = fixture(
        tmp_path,
        monkeypatch,
        purpose="swedish-observed-site-profiles",
        retained_depth=10,
        public_depth=20,
        retained_geometry=geometry,
        public_note={"invalid": "not source text"}
        if invalid_note
        else "Original sum not reported",
    )
    current = (tmp_path / "1.json").read_bytes()
    source = SourceIdentity("neotoma:dataset:1", "a" * 64, sha256(current).hexdigest())
    denial = DecisionRecord(
        "deny-coordinate-use",
        UseRequest(source, "coordinates", "analysis", access.purpose),
        "deny",
        "preparer",
        "reviewer",
        "independent_reviewer",
        "evidence",
    )
    result = materialize_count_details(
        evidence,
        access,
        historical_records=tmp_path,
        reviewer_records=(denial,) if deny_coordinates else (),
    )
    assert 1 in result.permitted and 1 not in result.metadata
    qualification = result.qualifications[1]
    assert qualification["metadata_status"] == (
        "source_metadata_invalid" if invalid_note else "current_metadata_differs"
    )
    if deny_coordinates:
        assert qualification["latitude_band"] == {
            "band": "unresolved",
            "reason": "coordinate_use_refused",
        }
        assert "coordinate_authorities" not in qualification
    else:
        assert qualification["latitude_band"] == {
            "band": "[58,61) degrees north",
            "reason": "whole_source_geometry",
        }
        authorities = qualification["coordinate_authorities"]
        assert {
            item["request"]["source"]["evidence_sha256"] for item in authorities
        } == {sha256(current).hexdigest()}
        assert {
            (item["request"]["data_class"], item["request"]["use"])
            for item in authorities
        } == {
            ("coordinates", "analysis"),
            ("coordinates", "internal"),
            ("coordinates", "derivative"),
            ("exports", "internal"),
        }
    assert (tmp_path / "part-001.json").read_bytes() == part
    assert (tmp_path / "1.json").read_bytes() == current


def test_observability_is_a_fresh_count_and_selected_metadata_use_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics_dev.source_completion.swedish_source_use.purposes import (
        CEREAL_OBSERVABILITY,
        CURRENT_CHRONOLOGY_PURPOSES,
    )

    evidence, access, _part = fixture(
        tmp_path, monkeypatch, purpose=CEREAL_OBSERVABILITY
    )
    result = materialize_count_details(evidence, access, historical_records=tmp_path)
    assert set(result.permitted) == set(result.metadata) == {1, 2}
    assert CEREAL_OBSERVABILITY not in CURRENT_CHRONOLOGY_PURPOSES
    receipt = result.receipt()
    assert receipt["purpose"] == CEREAL_OBSERVABILITY
    authorities = [
        item for group in receipt["permitted"].values() for item in group["authorities"]
    ] + [item for group in receipt["metadata_authorities"].values() for item in group]
    assert authorities
    for item in authorities:
        request = item["request"]
        assert request["purpose"] == CEREAL_OBSERVABILITY
        assert request["data_class"] in {"counts", "metadata", "exports"}
        assert request["use"] in {"analysis", "internal", "derivative"}
    for metadata in result.metadata.values():
        assert "geography" not in metadata.value
        assert all(
            "ages" not in sample for sample in metadata.value["samples"].values()
        )
    with pytest.raises(ValueError, match="fresh current public"):
        materialize_count_details(evidence, result, historical_records=tmp_path)
