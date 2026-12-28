"""Exercise the path-based source transaction and its withheld boundary."""

from hashlib import sha256
import json
from pathlib import Path

import pytest

from bijux_pollenomics.collection.sources.neotoma.production.models import (
    _BoundaryAuthority,
)
from bijux_pollenomics_dev.source_completion.swedish_register.occurrence_ownership import (
    country_boundary,
    public_scopes,
    query_scope,
)
from bijux_pollenomics_dev.source_completion.swedish_register.occurrence_ownership.source_transaction import (
    capture_sources,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use.neotoma_public import (
    _POLICY_URL,
)


def _fixture(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, str, Path]:
    policy = b"synthetic policy"
    for module in (public_scopes, query_scope):
        monkeypatch.setattr(module, "_POLICY_SHA256", sha256(policy).hexdigest())
    geometry: dict[str, dict[str, object]] = {
        "Sweden": {
            "features": [
                {
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [
                            [[10, 10], [13, 10], [13, 13], [10, 13], [10, 10]]
                        ],
                    }
                }
            ]
        }
    }
    authority = _BoundaryAuthority(
        geometry, "sha256:" + "a" * 64, "fixture", "sha256:" + "b" * 64
    )
    monkeypatch.setattr(
        country_boundary, "_load_validated_boundary_authority", lambda _: authority
    )

    def put(name: str, obj: object) -> tuple[str, str]:
        data = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
        path = tmp_path / name
        path.write_bytes(data)
        return str(path), sha256(data).hexdigest()

    manifest = {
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
    response = {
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
    response_dir = tmp_path / "responses"
    response_dir.mkdir()
    response_path = response_dir / "11.json"
    response_path.write_text(json.dumps(response))
    capture = {
        "policy_url": _POLICY_URL,
        "policy_sha256": sha256(policy).hexdigest(),
        "results": [
            {
                "dataset_id": 11,
                "url": "https://api.neotomadb.org/v2.0/data/downloads/11",
                "http_status": 200,
                "retrieved_utc": "2026-01-01T00:00:00+00:00",
                "response_sha256": sha256(response_path.read_bytes()).hexdigest(),
            },
            {"dataset_id": 12, "result": "unresolved"},
        ],
    }
    query = json.dumps(
        {"status": "success", "data": [{"site": {"siteid": 1}}]}
    ).encode()
    query_manifest = {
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
    mp, mh = put("manifest.json", manifest)
    pp, _ = put("policy", policy)
    qp, qh = put("query.json", query)
    qmp, qmh = put("query-manifest.json", query_manifest)
    cp, ch = put("capture.json", capture)
    config = {
        "source_manifest": mp,
        "source_manifest_sha256": mh,
        "policy": pp,
        "query_manifest": qmp,
        "query_manifest_sha256": qmh,
        "query": qp,
        "query_sha256": qh,
        "boundary_root": str(tmp_path),
        "boundary_authority_id": authority.authority_id,
        "captures": [
            {"receipt": cp, "receipt_sha256": ch, "responses": str(response_dir)}
        ],
    }
    path, pin = put("configuration.json", config)
    return Path(path), pin, response_path


def test_fresh_transaction_withholds_unavailable_and_rechecks_source(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path, pin, response = _fixture(tmp_path, monkeypatch)
    capture = capture_sources(path, pin)
    assert capture.response_loads == (11,)
    assert capture.scopes[0].metadata_status == "permitted"
    assert capture.scopes[1].metadata_status == "unavailable"
    assert not (response.parent / "12.json").exists()
    capture.assert_unchanged()
    response.write_bytes(response.read_bytes() + b" ")
    with pytest.raises(ValueError, match="changed"):
        capture.assert_unchanged()


def test_configuration_pin_is_checked_before_capture(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path, _, _ = _fixture(tmp_path, monkeypatch)
    with pytest.raises(ValueError, match="trusted pin"):
        capture_sources(path, "0" * 64)


@pytest.mark.parametrize("data_class", ["metadata", "coordinates"])
def test_explicit_denial_reaches_each_dataset_scope(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, data_class: str
) -> None:
    from bijux_pollenomics.evidence.source_use.decisions import (
        DecisionRecord,
        SourceIdentity,
        UseRequest,
    )

    path, pin, response = _fixture(tmp_path, monkeypatch)
    config = json.loads(path.read_bytes())
    source = SourceIdentity(
        "neotoma:dataset:11",
        config["captures"][0]["receipt_sha256"],
        sha256(response.read_bytes()).hexdigest(),
    )
    purpose = (
        public_scopes.METADATA_PURPOSE
        if data_class == "metadata"
        else public_scopes.COUNTRY_PURPOSE
    )
    record = DecisionRecord(
        "deny",
        UseRequest(source, data_class, "analysis", purpose),
        "deny",
        "preparer",
        "reviewer",
        "independent_reviewer",
        "synthetic-evidence",
    )
    capture = capture_sources(
        path, pin, reviewer_records=[record], verify_reviewer=lambda _: True
    )
    assessed = capture.scopes[0]
    assert (assessed.metadata_status == "refused") == (data_class == "metadata")
    assert (assessed.country_status == "refused") == (data_class == "coordinates")
    assert capture.response_loads == (11,)
    assert capture.scopes[1].metadata_status == "unavailable"


def test_explicit_query_denial_reaches_transaction_before_loading_query(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.evidence.source_use.decisions import (
        DecisionRecord,
        SourceIdentity,
        UseRequest,
    )
    from bijux_pollenomics.evidence.source_use.materialization import SourceUseRefusal

    path, pin, _ = _fixture(tmp_path, monkeypatch)
    config = json.loads(path.read_bytes())
    source = SourceIdentity(
        "neotoma:query:sweden-pollen:gpid:5392",
        config["query_manifest_sha256"],
        config["query_sha256"],
    )
    record = DecisionRecord(
        "deny-query",
        UseRequest(source, "metadata", "analysis", query_scope.QUERY_PURPOSE),
        "deny",
        "preparer",
        "reviewer",
        "independent_reviewer",
        "synthetic-evidence",
    )
    Path(config["query"]).unlink()
    with pytest.raises(SourceUseRefusal):
        capture_sources(
            path, pin, reviewer_records=[record], verify_reviewer=lambda _: True
        )


def test_public_publisher_and_reader_preserve_conditional_alias_occurrences(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from types import SimpleNamespace

    from bijux_pollenomics_dev.source_completion.swedish_register.occurrence_ownership import (
        audit,
        reader,
    )

    path, pin, _ = _fixture(tmp_path, monkeypatch)
    (tmp_path / "artifacts").mkdir()
    monkeypatch.setattr(
        audit, "_runtime_sources", lambda _: {"controlled-owner": b"unchanged"}
    )
    monkeypatch.setattr(
        vars(audit)["subprocess"],
        "run",
        lambda *_args, **_kwargs: SimpleNamespace(stdout="a" * 40),
    )
    hypotheses = {
        "neotoma:dataset:11": ("resolved", "conditional-owner"),
        "neotoma:dataset:12": ("resolved", "conditional-owner"),
    }
    output = tmp_path / "artifacts" / "audit"
    manifest_sha = audit.publish(
        tmp_path, path, pin, output, alias_hypotheses=hypotheses
    )
    result = reader.read_audit(output, manifest_sha)
    report = result["alias_hypotheses"]
    assert report["summary"] == {
        "source_occurrences": 2,
        "resolved_independent_owners": 1,
        "unresolved_occurrences": 0,
    }
    assert [row["source_occurrence"] for row in report["occurrences"]] == list(
        hypotheses
    )
    assert all(
        row["source_manifest_sha256"] == result["source_manifest_sha256"]
        for row in report["occurrences"]
    )
    assert (
        report["interpretation"]
        == "conditional_hypotheses_not_verified_physical_identity"
    )
    assert result["withheld"][0]["sample_support"] == "unknown"
    assert all(
        row["scientific_screen_status"] == "not_assessed"
        for row in result["selected_occurrences"]
    )
    first_only = {
        "neotoma:dataset:11": ("resolved", "conditional-owner"),
        "neotoma:dataset:12": ("unresolved", None),
    }
    baseline_output = tmp_path / "artifacts" / "one-resolved"
    baseline_sha = audit.publish(
        tmp_path, path, pin, baseline_output, alias_hypotheses=first_only
    )
    baseline = reader.read_audit(baseline_output, baseline_sha)["alias_hypotheses"]
    assert (
        baseline["summary"]["resolved_independent_owners"]
        == report["summary"]["resolved_independent_owners"]
        == 1
    )
    assert baseline["summary"]["unresolved_occurrences"] == 1
    assert len(baseline["occurrences"]) == len(report["occurrences"]) == 2
    altered_path = baseline_output / "occurrences.json"
    altered = json.loads(altered_path.read_bytes())
    altered["source_scopes"][0]["country_status"] = "refused"
    altered["source_scopes"][0]["country_source"] = None
    altered["source_scopes"][0]["country_projection"] = None
    altered_bytes = (
        json.dumps(altered, sort_keys=True, separators=(",", ":")) + "\n"
    ).encode()
    altered_path.write_bytes(altered_bytes)
    altered_manifest_path = baseline_output / "manifest.json"
    altered_manifest = json.loads(altered_manifest_path.read_bytes())
    altered_manifest["occurrences_sha256"] = sha256(altered_bytes).hexdigest()
    altered_manifest_bytes = (
        json.dumps(altered_manifest, sort_keys=True, separators=(",", ":")) + "\n"
    ).encode()
    altered_manifest_path.write_bytes(altered_manifest_bytes)
    with pytest.raises(ValueError, match="Country disposition lacks"):
        reader.read_audit(baseline_output, sha256(altered_manifest_bytes).hexdigest())
    payload_path = output / "occurrences.json"
    payload = json.loads(payload_path.read_bytes())
    payload["summary"]["source_occurrences"] += 1
    payload_bytes = (
        json.dumps(payload, sort_keys=True, separators=(",", ":")) + "\n"
    ).encode()
    payload_path.write_bytes(payload_bytes)
    manifest_path = output / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    manifest["occurrences_sha256"] = sha256(payload_bytes).hexdigest()
    manifest_bytes = (
        json.dumps(manifest, sort_keys=True, separators=(",", ":")) + "\n"
    ).encode()
    manifest_path.write_bytes(manifest_bytes)
    with pytest.raises(ValueError, match="summary"):
        reader.read_audit(output, sha256(manifest_bytes).hexdigest())


@pytest.mark.parametrize("data_class", ["metadata", "coordinates"])
def test_public_publisher_preserves_authenticated_denial(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, data_class: str
) -> None:
    from types import SimpleNamespace

    from bijux_pollenomics.evidence.source_use.decisions import (
        DecisionRecord,
        SourceIdentity,
        UseRequest,
    )
    from bijux_pollenomics_dev.source_completion.swedish_register.occurrence_ownership import (
        audit,
        reader,
    )

    path, pin, response = _fixture(tmp_path, monkeypatch)
    config = json.loads(path.read_bytes())
    source = SourceIdentity(
        "neotoma:dataset:11",
        config["captures"][0]["receipt_sha256"],
        sha256(response.read_bytes()).hexdigest(),
    )
    purpose = (
        public_scopes.METADATA_PURPOSE
        if data_class == "metadata"
        else public_scopes.COUNTRY_PURPOSE
    )
    denial = DecisionRecord(
        "deny",
        UseRequest(source, data_class, "analysis", purpose),
        "deny",
        "preparer",
        "reviewer",
        "independent_reviewer",
        "synthetic-evidence",
    )
    (tmp_path / "artifacts").mkdir()
    monkeypatch.setattr(
        audit, "_runtime_sources", lambda _: {"controlled-owner": b"unchanged"}
    )
    monkeypatch.setattr(
        vars(audit)["subprocess"],
        "run",
        lambda *_args, **_kwargs: SimpleNamespace(stdout="a" * 40),
    )
    output = tmp_path / "artifacts" / "denial"
    manifest_sha = audit.publish(
        tmp_path,
        path,
        pin,
        output,
        reviewer_records=[denial],
        verify_reviewer=lambda _: True,
    )
    result = reader.read_audit(output, manifest_sha)
    assert result["reviewer_context"] == "supplied_records_assessed"
    if data_class == "metadata":
        assert result["source_scopes"][0]["metadata_status"] == "refused"
        assert result["withheld"][0]["sample_support"] == "unknown"
        assert not result["surfaces"]["dataset"]
    else:
        assert result["source_scopes"][0]["country_status"] == "refused"
        assert result["surfaces"]["site"][0]["country_code"] == "UNASSIGNED"


def test_shared_site_with_mixed_country_authority_retains_both_datasets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from types import SimpleNamespace

    from bijux_pollenomics.evidence.source_use.decisions import (
        DecisionRecord,
        SourceIdentity,
        UseRequest,
    )
    from bijux_pollenomics_dev.source_completion.swedish_register.occurrence_ownership import (
        audit,
        reader,
    )

    path, _, response = _fixture(tmp_path, monkeypatch)
    config = json.loads(path.read_bytes())
    second = json.loads(response.read_bytes())
    second_dataset = second["data"][0]["site"]["collectionunit"]["dataset"]
    second_dataset["datasetid"] = 12
    second_dataset["samples"] = [{"sampleid": 4}]
    second_raw = json.dumps(second).encode()
    (response.parent / "12.json").write_bytes(second_raw)
    capture_path = Path(config["captures"][0]["receipt"])
    capture = json.loads(capture_path.read_bytes())
    capture["results"][1] = {
        "dataset_id": 12,
        "url": "https://api.neotomadb.org/v2.0/data/downloads/12",
        "http_status": 200,
        "retrieved_utc": "2026-01-01T00:00:00+00:00",
        "response_sha256": sha256(second_raw).hexdigest(),
    }
    capture_raw = json.dumps(capture).encode()
    capture_path.write_bytes(capture_raw)
    config["captures"][0]["receipt_sha256"] = sha256(capture_raw).hexdigest()
    raw = json.dumps(config).encode()
    path.write_bytes(raw)
    pin = sha256(raw).hexdigest()
    source = SourceIdentity(
        "neotoma:dataset:12",
        sha256(capture_raw).hexdigest(),
        sha256(second_raw).hexdigest(),
    )
    denial = DecisionRecord(
        "deny-country",
        UseRequest(source, "coordinates", "analysis", public_scopes.COUNTRY_PURPOSE),
        "deny",
        "preparer",
        "reviewer",
        "independent_reviewer",
        "synthetic-evidence",
    )
    (tmp_path / "artifacts").mkdir()
    monkeypatch.setattr(
        audit, "_runtime_sources", lambda _: {"controlled-owner": b"unchanged"}
    )
    monkeypatch.setattr(
        vars(audit)["subprocess"],
        "run",
        lambda *_args, **_kwargs: SimpleNamespace(stdout="a" * 40),
    )
    output = tmp_path / "artifacts" / "mixed-country"
    manifest_sha = audit.publish(
        tmp_path,
        path,
        pin,
        output,
        reviewer_records=[denial],
        verify_reviewer=lambda _: True,
        alias_hypotheses={
            "neotoma:dataset:11": ("resolved", "controlled-owner"),
            "neotoma:dataset:12": ("resolved", "controlled-owner"),
        },
    )
    result = reader.read_audit(output, manifest_sha)
    assert len(result["surfaces"]["dataset"]) == len(result["surfaces"]["sample"]) == 2
    assert result["surfaces"]["site"][0]["country_code"] == "UNASSIGNED"
    assert (
        result["surfaces"]["site"][0]["country_decision_status"]
        == "mixed_country_evidence"
    )
    assert [row["country_status"] for row in result["source_scopes"]] == [
        "permitted_for_private_derivation",
        "refused",
    ]
    assert (
        result["source_scopes"][0]["country_projection"]["final_country_code"] == "SE"
    )
    assert result["source_scopes"][1]["country_projection"] is None
    first_manifest = json.loads(Path(config["source_manifest"]).read_bytes())
    first_manifest.update(
        requested_dataset_ids=[11],
        requested_dataset_count=1,
        downloaded_dataset_ids=[11],
        downloaded_dataset_count=1,
        row_count=1,
    )
    first_manifest["parts"][0].update(
        row_count=1, downloaded_dataset_count=1, downloaded_dataset_ids=[11]
    )
    first_manifest_raw = json.dumps(first_manifest).encode()
    first_manifest_path = tmp_path / "single-manifest.json"
    first_manifest_path.write_bytes(first_manifest_raw)
    first_capture = dict(capture)
    first_capture["results"] = [capture["results"][0]]
    first_capture_raw = json.dumps(first_capture).encode()
    first_capture_path = tmp_path / "single-capture.json"
    first_capture_path.write_bytes(first_capture_raw)
    first_config = dict(config)
    first_config["source_manifest"] = str(first_manifest_path)
    first_config["source_manifest_sha256"] = sha256(first_manifest_raw).hexdigest()
    first_config["captures"] = [
        {
            "receipt": str(first_capture_path),
            "receipt_sha256": sha256(first_capture_raw).hexdigest(),
            "responses": str(response.parent),
        }
    ]
    first_config_raw = json.dumps(first_config).encode()
    first_config_path = tmp_path / "single-configuration.json"
    first_config_path.write_bytes(first_config_raw)
    first_output = tmp_path / "artifacts" / "single-export"
    first_pin = audit.publish(
        tmp_path,
        first_config_path,
        sha256(first_config_raw).hexdigest(),
        first_output,
        alias_hypotheses={"neotoma:dataset:11": ("resolved", "controlled-owner")},
    )
    first_aliases = reader.read_audit(first_output, first_pin)["alias_hypotheses"]
    second_aliases = result["alias_hypotheses"]
    assert (
        first_aliases["summary"]["resolved_independent_owners"]
        == second_aliases["summary"]["resolved_independent_owners"]
        == 1
    )
    assert first_aliases["summary"]["source_occurrences"] == 1
    assert second_aliases["summary"]["source_occurrences"] == 2
    assert len({row["source_occurrence"] for row in second_aliases["occurrences"]}) == 2
    assert all(
        row["source_manifest_sha256"] == result["source_manifest_sha256"]
        for row in second_aliases["occurrences"]
    )
