"""Assess separate current-source scopes without opening unavailable payloads."""

from hashlib import sha256
import json
from typing import Any

import pytest

from bijux_pollenomics.evidence.source_use.decisions import (
    DecisionRecord,
    SourceIdentity,
    UseRequest,
)
from bijux_pollenomics_dev.source_completion.swedish_register.occurrence_ownership import (
    public_scopes as scopes,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use.neotoma_public import (
    _POLICY_URL,
)


def fixture(monkeypatch: pytest.MonkeyPatch) -> tuple[bytes, bytes, bytes, bytes]:
    policy = b"synthetic policy, no real source grant"
    policy_sha = sha256(policy).hexdigest()
    monkeypatch.setattr(scopes, "_POLICY_SHA256", policy_sha)
    source = {
        "status": "success",
        "data": [
            {
                "site": {
                    "siteid": 1,
                    "geography": '{"type":"Point","coordinates":[11,12]}',
                    "geopolitical": ["Sweden"],
                    "collectionunit": {
                        "collectionunitid": 2,
                        "dataset": {
                            "datasetid": 11,
                            "database": "European Pollen Database",
                            "doi": ["10.1234/synthetic"],
                            "samples": [{"sampleid": 3}],
                        },
                    },
                }
            }
        ],
    }
    response = json.dumps(source).encode()
    capture = json.dumps(
        {
            "policy_url": _POLICY_URL,
            "policy_sha256": policy_sha,
            "results": [
                {
                    "dataset_id": 11,
                    "url": "https://api.neotomadb.org/v2.0/data/downloads/11",
                    "http_status": 200,
                    "retrieved_utc": "2026-01-01T00:00:00+00:00",
                    "response_sha256": sha256(response).hexdigest(),
                },
                {"dataset_id": 12, "result": "unresolved"},
            ],
        }
    ).encode()
    manifest = json.dumps(
        {
            "source": "Neotoma",
            "datasettype": "pollen",
            "requested_dataset_ids": [11, 12],
            "requested_dataset_count": 2,
            "downloaded_dataset_ids": [11, 12],
            "downloaded_dataset_count": 2,
            "row_count": 2,
            "part_count": 1,
            "parts": [
                {
                    "filename": "part-001.json",
                    "part_number": 1,
                    "row_count": 2,
                    "downloaded_dataset_count": 2,
                    "downloaded_dataset_ids": [11, 12],
                }
            ],
        }
    ).encode()
    return policy, response, capture, manifest


def assess(
    data: tuple[bytes, bytes, bytes, bytes],
    identity: int = 11,
    *,
    records: tuple[DecisionRecord, ...] = (),
) -> scopes.PublicScopes:
    policy, response, capture, manifest = data
    return scopes.assess_public_scopes(
        manifest,
        sha256(manifest).hexdigest(),
        identity,
        policy=policy,
        capture_receipt=capture,
        trusted_capture_sha256=sha256(capture).hexdigest(),
        load_public_response=lambda _: response,
        reviewer_records=records,
        verify_reviewer=lambda _: True,
    )


def test_public_metadata_and_country_have_separate_private_scopes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    data = fixture(monkeypatch)
    result = assess(data)
    assert result.metadata_status == "permitted"
    assert result.country_status == "permitted_for_private_derivation"
    assert result.metadata is not None and result.country is not None
    assert result.metadata.plan.purpose == scopes.METADATA_PURPOSE
    assert result.country.plan.purpose == scopes.COUNTRY_PURPOSE
    assert all(
        dict(record.conditions)["field_scope"]
        == "site-unit-dataset-sample-identities-and-source-geopolitical"
        for record in result.metadata.authorities
    )
    assert all(
        dict(record.conditions)["field_scope"]
        == "source-geometry-for-boundary-derived-country-only"
        for record in result.country.authorities
    )
    assert result.metadata.value["sample_ids"] == [3]
    assert result.country.value["scope"] == "private_country_derivation_only"
    assert "coordinates" not in repr(result.metadata.value)
    assert "coordinates" not in repr(result.country.value)


def test_unavailable_source_never_invokes_loader(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    policy, _, capture, manifest = fixture(monkeypatch)

    def forbidden(_: int) -> bytes:
        raise AssertionError("unavailable public payload was opened")

    result = scopes.assess_public_scopes(
        manifest,
        sha256(manifest).hexdigest(),
        12,
        policy=policy,
        capture_receipt=capture,
        trusted_capture_sha256=sha256(capture).hexdigest(),
        load_public_response=forbidden,
    )
    assert result.metadata_status == result.country_status == "unavailable"
    assert result.metadata is None and result.country is None


@pytest.mark.parametrize(
    ("data_class", "purpose", "metadata_status", "country_status"),
    [
        (
            "metadata",
            scopes.METADATA_PURPOSE,
            "refused",
            "permitted_for_private_derivation",
        ),
        ("coordinates", scopes.COUNTRY_PURPOSE, "permitted", "refused"),
    ],
)
def test_explicit_field_refusal_does_not_authorize_other_scope(
    monkeypatch: pytest.MonkeyPatch,
    data_class: str,
    purpose: str,
    metadata_status: str,
    country_status: str,
) -> None:
    data = fixture(monkeypatch)
    source = SourceIdentity(
        "neotoma:dataset:11", sha256(data[2]).hexdigest(), sha256(data[1]).hexdigest()
    )
    decision = DecisionRecord(
        "deny",
        UseRequest(source, data_class, "analysis", purpose),
        "deny",
        "preparer",
        "reviewer",
        "independent_reviewer",
        "controlled-evidence",
    )
    result = assess(data, records=(decision,))
    assert result.metadata_status == metadata_status
    assert result.country_status == country_status


def test_wrong_capture_or_policy_refuses_before_source_read(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    policy, _, capture, manifest = fixture(monkeypatch)
    calls: list[int] = []

    def unexpected_load(identity: int) -> bytes:
        calls.append(identity)
        return b""

    with pytest.raises(ValueError, match="trusted identity"):
        scopes.assess_public_scopes(
            manifest,
            sha256(manifest).hexdigest(),
            11,
            policy=policy,
            capture_receipt=capture,
            trusted_capture_sha256="0" * 64,
            load_public_response=unexpected_load,
        )
    assert not calls


@pytest.mark.parametrize(
    "level", ["envelope", "entry", "site", "outer_dataset", "unit", "dataset", "sample"]
)
def test_explicit_restriction_refuses_and_never_emits_fields(
    monkeypatch: pytest.MonkeyPatch,
    level: str,
) -> None:
    policy, response, capture, manifest = fixture(monkeypatch)
    document: dict[str, Any] = json.loads(response)
    entry = document["data"][0]
    site = entry["site"]
    unit = site["collectionunit"]
    dataset = unit["dataset"]
    site["dataset"] = {}
    owner = {
        "envelope": document,
        "entry": entry,
        "site": site,
        "outer_dataset": site["dataset"],
        "unit": unit,
        "dataset": dataset,
        "sample": dataset["samples"][0],
    }[level]
    owner["restricted"] = True
    response = json.dumps(document).encode()
    record = json.loads(capture)
    record["results"][0]["response_sha256"] = sha256(response).hexdigest()
    capture = json.dumps(record).encode()
    result = assess((policy, response, capture, manifest))
    assert result.metadata_status == result.country_status == "refused"
    assert result.metadata is None and result.country is None


def test_unknown_capture_disposition_cannot_be_reinterpreted_as_available(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    policy, response, capture, manifest = fixture(monkeypatch)
    record = json.loads(capture)
    record["results"][0]["status"] = "review_pending"
    capture = json.dumps(record).encode()
    with pytest.raises(ValueError, match="Unknown public capture disposition"):
        assess((policy, response, capture, manifest))


def test_changed_response_or_duplicate_receipt_refuses(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    policy, response, capture, manifest = fixture(monkeypatch)
    with pytest.raises(ValueError, match="differs from its capture"):
        assess((policy, response + b" ", capture, manifest))
    document = json.loads(capture)
    document["results"].append(dict(document["results"][0]))
    with pytest.raises(ValueError, match="duplicated"):
        assess((policy, response, json.dumps(document).encode(), manifest))
