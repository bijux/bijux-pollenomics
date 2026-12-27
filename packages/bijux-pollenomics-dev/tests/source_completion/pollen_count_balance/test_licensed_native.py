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


def fixture(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    purpose: str = "swedish-count-balance",
) -> tuple[NeotomaEvidence, CountAccess, bytes]:
    def encode(value: Any) -> bytes:
        return json.dumps(value, sort_keys=True).encode()

    def site(identity: int) -> dict[str, Any]:
        return {
            "siteid": identity,
            "geography": {"coordinates": [60, 10]},
            "collectionunit": {
                "collectionunitid": identity,
                "chronologies": [{"unsupported": "not returned"}],
                "dataset": {
                    "datasetid": identity,
                    "database": "European Pollen Database",
                    "doi": [f"10.21233/{identity}-old", f"10.21233/{identity}-current"],
                    "datasetnotes": "Original sum not reported",
                    "datasetpi": [
                        {"contactname": "Named source author", "email": "excluded"}
                    ],
                    "samples": [
                        {
                            "sampleid": identity * 10,
                            "depth": 2.125,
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
        1: encode({"status": "success", "data": [{"site": site(1)}]}),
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


@pytest.mark.parametrize(
    "purpose",
    [
        "swedish-count-balance",
        "swedish-repeat-dataset-review",
        "swedish-counting-protocol-review",
        "swedish-cereal-laboratory-review",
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
    encoded = json.dumps(metadata)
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
    "purpose", ["swedish-count-balance", "swedish-cereal-laboratory-review"]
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
    assert "geography" not in json.dumps(result.metadata[1].value)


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
