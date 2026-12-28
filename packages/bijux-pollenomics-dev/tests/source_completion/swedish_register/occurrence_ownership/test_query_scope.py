"""Bind native query occurrences to a separately reviewed source edition."""

from hashlib import sha256
import json
from typing import Any

import pytest

from bijux_pollenomics.evidence.source_use.decisions import (
    DecisionRecord,
    SourceIdentity,
    UseRequest,
)
from bijux_pollenomics.evidence.source_use.materialization import SourceUseRefusal
from bijux_pollenomics_dev.source_completion.swedish_register.occurrence_ownership import (
    query_scope,
)


def fixture(monkeypatch: pytest.MonkeyPatch) -> tuple[bytes, bytes, bytes]:
    policy = b"synthetic public policy"
    monkeypatch.setattr(query_scope, "_POLICY_SHA256", sha256(policy).hexdigest())
    query = json.dumps(
        {
            "status": "success",
            "data": [
                {"site": {"siteid": 1}},
                {"site": {"siteid": 1}},
                {"site": {"siteid": 2}},
            ],
        }
    ).encode()
    manifest = json.dumps(
        {
            "schema_version": "swedish-cohort-metadata-source.v1",
            "captured_at_utc": "2026-01-01T00:00:00+00:00",
            "sources": [
                {
                    "file": query_scope.QUERY_FILE,
                    "url": query_scope.QUERY_URL,
                    "http_status": 200,
                    "bytes": len(query),
                    "sha256": sha256(query).hexdigest(),
                }
            ],
        }
    ).encode()
    return policy, query, manifest


def assess(data: tuple[bytes, bytes, bytes], **kwargs: Any) -> Any:
    policy, query, manifest = data
    return query_scope.assess_query_membership(
        policy=policy,
        source_manifest=manifest,
        trusted_manifest_sha256=sha256(manifest).hexdigest(),
        trusted_query_sha256=sha256(query).hexdigest(),
        load_query=lambda: query,
        **kwargs,
    )


def test_query_occurrences_preserve_duplicate_site_exports(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    result = assess(fixture(monkeypatch))
    rows = result.value["occurrences"]
    assert [row["source_index"] for row in rows] == [0, 1, 2]
    assert [row["source_site_id"] for row in rows] == [1, 1, 2]
    assert result.plan.purpose == query_scope.QUERY_PURPOSE
    assert all(
        dict(record.conditions)["field_scope"]
        == "query-occurrence-ordinal-and-native-site-identity"
        for record in result.authorities
    )


def test_occurrence_digest_uses_only_authorized_fields(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    policy, query, manifest = fixture(monkeypatch)
    original = assess((policy, query, manifest)).value
    document = json.loads(query)
    document["data"][0]["site"]["geography"] = {
        "type": "Point",
        "coordinates": [15, 60],
    }
    altered_query = json.dumps(document).encode()
    declaration = json.loads(manifest)
    declaration["sources"][0]["sha256"] = sha256(altered_query).hexdigest()
    declaration["sources"][0]["bytes"] = len(altered_query)
    changed = assess((policy, altered_query, json.dumps(declaration).encode())).value
    assert changed["query_sha256"] != original["query_sha256"]
    assert changed["occurrences"] == original["occurrences"]
    assert "coordinates" not in repr(changed)


def test_explicit_denial_refuses_before_loading_query(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    policy, query, manifest = fixture(monkeypatch)
    source = SourceIdentity(
        "neotoma:query:sweden-pollen:gpid:5392",
        sha256(manifest).hexdigest(),
        sha256(query).hexdigest(),
    )
    denial = DecisionRecord(
        "deny-query",
        UseRequest(source, "metadata", "analysis", query_scope.QUERY_PURPOSE),
        "deny",
        "preparer",
        "reviewer",
        "independent_reviewer",
        "controlled-evidence",
    )

    def forbidden() -> bytes:
        raise AssertionError("denied query was opened")

    with pytest.raises(SourceUseRefusal):
        query_scope.assess_query_membership(
            policy=policy,
            source_manifest=manifest,
            trusted_manifest_sha256=sha256(manifest).hexdigest(),
            trusted_query_sha256=sha256(query).hexdigest(),
            load_query=forbidden,
            reviewer_records=(denial,),
            verify_reviewer=lambda _: True,
        )


def test_generic_allow_does_not_authorize_query_fields(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    policy, query, manifest = fixture(monkeypatch)
    source = SourceIdentity(
        "neotoma:query:sweden-pollen:gpid:5392",
        sha256(manifest).hexdigest(),
        sha256(query).hexdigest(),
    )
    broad = DecisionRecord(
        "broad",
        UseRequest(source, "metadata", "analysis", query_scope.QUERY_PURPOSE),
        "allow",
        "preparer",
        "reviewer",
        "independent_reviewer",
        "controlled-evidence",
    )

    def forbidden() -> bytes:
        raise AssertionError("query was opened under an unbound authority")

    with pytest.raises(SourceUseRefusal, match="field scope"):
        query_scope.assess_query_membership(
            policy=policy,
            source_manifest=manifest,
            trusted_manifest_sha256=sha256(manifest).hexdigest(),
            trusted_query_sha256=sha256(query).hexdigest(),
            load_query=forbidden,
            reviewer_records=(broad,),
            verify_reviewer=lambda _: True,
        )


def test_foreign_query_source_or_changed_bytes_refuses(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    policy, query, manifest = fixture(monkeypatch)
    changed = json.loads(manifest)
    changed["sources"][0]["url"] = "https://example.invalid/source"
    with pytest.raises(ValueError, match="source capture"):
        assess((policy, query, json.dumps(changed).encode()))
    with pytest.raises(SourceUseRefusal, match="differs"):
        query_scope.assess_query_membership(
            policy=policy,
            source_manifest=manifest,
            trusted_manifest_sha256=sha256(manifest).hexdigest(),
            trusted_query_sha256=sha256(query).hexdigest(),
            load_query=lambda: query + b" ",
        )


def test_query_restriction_and_boolean_site_identity_are_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    policy, query, manifest = fixture(monkeypatch)
    for changed in ("restricted", "boolean_id"):
        document = json.loads(query)
        site = document["data"][0]["site"]
        if changed == "restricted":
            site["restricted"] = True
        else:
            site["siteid"] = True
        source = json.dumps(document).encode()
        declaration = json.loads(manifest)
        declaration["sources"][0]["sha256"] = sha256(source).hexdigest()
        declaration["sources"][0]["bytes"] = len(source)
        with pytest.raises(ValueError):
            assess((policy, source, json.dumps(declaration).encode()))
