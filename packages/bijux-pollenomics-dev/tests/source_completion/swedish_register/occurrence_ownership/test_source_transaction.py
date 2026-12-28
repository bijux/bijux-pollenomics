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
